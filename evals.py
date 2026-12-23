"""Run the skills' evals: send Claude requests a user might make, with this checkout's
plugins, and check what it does. README.md explains them, under "Evals"."""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from collections.abc import Iterator
from datetime import datetime
from fnmatch import fnmatch
from pathlib import Path
from statistics import median
from typing import Any

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "eval-results"
# Always the same models and effort, so that scores from different days compare. The judge
# reads the answers for the checks that need judgment.
MODEL = "claude-opus-5-6"
EFFORT = "medium"
JUDGE = "claude-haiku-5-5"
CEILING = 1.0  # US dollars per session, at list price
FULL_RUNS = 3
# The kinds of tokens and the plan's limits, by Claude Code's names for them.
TOKENS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens",
          "output_tokens")
LIMITS = {"five_hour": "5-hour", "seven_day": "weekly"}

# The tools a case may ask for. None of them can make an image: "sidecar make" and
# image-tools are left out on purpose, since they use the limits of other services.
ALLOWED = [
    "Write", "Edit", "Bash(book-search:*)",
    *(f"Bash({command} {action}:*)" for command in ("book-library", "gallery")
      for action in ("check", "sidecar new", "sidecar check")),
]


def tags(case: Path) -> list[str]:
    """The tags in the front matter of a case's prompt.md, such as `tags: [trigger]`."""
    found = re.search(r"^tags: \[(.*)\]", (case / "prompt.md").read_text("utf-8"), re.MULTILINE)
    return [tag.strip() for tag in found.group(1).split(",")] if found else []


def sessions(result: dict[str, Any]) -> Iterator[tuple[str, str, dict[str, Any]]]:
    """A run's sessions, each with its case and "with" or "without" (the plugins)."""
    for case in result["cases"]:
        for arm, runs in case["arms"].items():
            for session in runs:
                yield case["name"], arm, session


def add_usage(file: Path) -> None:
    """Add to a run's results what Claude Code leaves out of them: the effort, each session's
    tokens, and the share of the plan's limits that was used up during the run."""
    result = json.loads(file.read_text("utf-8"))
    readings = defaultdict(list)  # of each limit: the time, when it resets, the share used
    for _, _, session in sessions(result):
        if session["error"]:
            continue  # it didn't finish, so its tokens say little about the next run
        with open(session["tracePath"], encoding="utf-8") as transcript:
            for event in map(json.loads, transcript):
                if event["type"] == "result":
                    session["tokens"] = {kind: event["usage"][kind] for kind in TOKENS}
                elif event["type"] == "rate_limit_event":
                    for limit, now in event["rate_limit_info"].get("unifiedWindows", {}).items():
                        readings[limit].append(
                            (event["written_at"], now["resetsAt"], now["utilization"]))
    result["suite"]["effort"] = EFFORT
    result["limits"] = {}
    for limit, seen in readings.items():
        (_, first_reset, start), (_, last_reset, end) = min(seen), max(seen)
        if first_reset == last_reset:  # otherwise the count started again during the run
            result["limits"][limit] = round(end - start, 2)
    file.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")


def estimate(plan: list[tuple[str, int, int]], model: str) -> str:
    """What a run would use, going by the medians of earlier ones with this model and effort.
    `plan` holds each case, with its number of sessions with the plugins and without them."""
    earlier = defaultdict(list)  # by case and arm: each session's cost, tokens, cached tokens
    risen: dict[str, float] = defaultdict(float)  # by limit: the share that earlier runs used,
    spent: dict[str, float] = defaultdict(float)  # and what those runs cost
    for file in RESULTS.glob("*/aggregate-result.json"):
        result = json.loads(file.read_text("utf-8"))
        if (result["suite"]["modelOverride"], result["suite"].get("effort")) != (model, EFFORT):
            continue
        for case, arm, session in sessions(result):
            if "tokens" in session:
                earlier[case, arm].append((session["costUsd"], sum(session["tokens"].values()),
                                           session["tokens"]["cache_read_input_tokens"]))
        for limit, share in result["limits"].items():
            risen[limit] += share
            spent[limit] += result["costUsd"]

    table: dict[str, list[float]] = {}  # by case: sessions, cost, tokens, cached tokens
    notes = {}
    for case, runs, baseline in plan:
        table[case] = [runs + baseline, 0, 0, 0]
        counts = {arm: count for arm, count in (("with", runs), ("without", baseline)) if count}
        for arm, count in counts.items():
            for column, values in enumerate(zip(*earlier[case, arm], strict=True), 1):
                table[case][column] += count * median(values)
        if missing := [arm for arm in counts if not earlier[case, arm]]:
            notes[case] = f"no earlier run {' or '.join(missing)} the plugins"
    table["total"] = [sum(column) for column in zip(*table.values(), strict=True)]

    width = max(map(len, table))
    lines = [f"Expected use with {model} at {EFFORT} effort, going by the medians of earlier runs:",
             f"{'CASE':{width}}  SESSIONS     COST   TOKENS  FROM CACHE"]
    for name, (number, cost, tokens, cached) in table.items():
        use = f"{f'${cost:.2f}':>7}  {tokens / 1000:6,.0f}K  {cached / 1000:9,.0f}K" if cost else ""
        lines.append(f"{name:{width}}  {number:8.0f}  {use}  {notes.get(name, '')}".rstrip())
    if notes:
        lines.append("The total leaves out what has no earlier run.")
    shares = [f"{table['total'][1] * risen[limit] / spent[limit]:.1%} of the {name} limit"
              for limit, name in LIMITS.items() if risen[limit]]
    if shares:
        lines.append(f"On your plan, that is about {' and '.join(shares)}.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    cases = sorted(prompt.parent for prompt in ROOT.glob("plugins/*/evals/*/prompt.md"))
    plugins = sorted({case.parents[1].name for case in cases})
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plugin", nargs="?", choices=plugins,
                        help="run only this plugin's cases (default: every plugin's)")
    parser.add_argument("--case", default="*", metavar="NAME",
                        help='run only the cases with this name, such as "spoiler-*"')
    parser.add_argument("--full", action="store_true",
                        help="run each case three times instead of once, and compare the "
                             "answers with three runs without the plugin")
    parser.add_argument("--estimate", action="store_true",
                        help="start nothing, and show what the run would use: its sessions, "
                             "cost, tokens and share of your plan's limits")
    parser.add_argument("--model", default=MODEL,
                        help="the model to run them with (default: %(default)s)")
    parser.add_argument("--keep-temp", action="store_true",
                        help="keep each session's folder and transcript, and print where")
    args = parser.parse_args(argv)

    chosen = [case for case in cases
              if args.plugin in (None, case.parents[1].name) and fnmatch(case.name, args.case)]
    if not chosen:
        parser.error("no case matches")
    for case in chosen:
        if len({"trigger", "answer"} & set(tags(case))) != 1:
            parser.error(f"{case.name}: its prompt.md needs the tag trigger or answer")
    # (tag, runs with the plugin, runs without it). The trigger cases only check which
    # skill starts, and without the plugins none can.
    groups = [("trigger", FULL_RUNS, 0), ("answer", FULL_RUNS, FULL_RUNS)] if args.full else [
        ("trigger", 1, 0), ("answer", 1, 0)]
    counts = {tag: sum(tag in tags(case) for case in chosen) for tag, _, _ in groups}
    plan = [(case.name, runs, baseline) for tag, runs, baseline in groups
            for case in chosen if tag in tags(case)]
    if args.estimate:
        print(estimate(plan, args.model))
        return 0
    if sys.platform == "win32":
        # Claude Code can't confine the commands Claude runs on Windows itself, so the evals
        # run in WSL, from the same folder.
        if shutil.which("wsl") is None:
            parser.error("the evals run in WSL, which isn't installed; see README.md")
        again = shlex.join(["python3", "evals.py", *(sys.argv[1:] if argv is None else argv)])
        return subprocess.run(
            ["wsl", "--cd", str(ROOT), "--exec", "bash", "-lc", again]).returncode

    # Windows' folders are on WSL's PATH. Claude Code can't check some of them, which stops
    # the evals, and no Windows program should run in one.
    path = [folder for folder in os.environ["PATH"].split(os.pathsep)
            if not folder.startswith("/mnt/")]
    claude, uv = (shutil.which(command, path=os.pathsep.join(path)) for command in ("claude", "uv"))
    if claude is None or uv is None:
        parser.error("Claude Code or uv isn't installed here; see README.md")

    print(f"Cases: {', '.join(case.name for case in chosen)}\n"
          f"Claude sessions to start: {sum(runs + baseline for _, runs, baseline in plan)}, "
          f"with {args.model} at {EFFORT} effort", flush=True)

    # The sandbox around Claude's commands hides the home folder and /mnt, and makes /tmp
    # read-only, but shows the folders on the PATH. So this folder holds the sessions' own
    # folders, and this checkout's commands with everything they need. Its path is short
    # because the sandbox can't use a socket whose path is longer than 107 characters.
    status = 0
    started = f"{datetime.now():%Y-%m-%dT%H-%M-%S}"
    with tempfile.TemporaryDirectory(
            prefix=".evals-", dir=Path.home(), delete=not args.keep_temp) as temp:
        commands = Path(temp, "commands")
        subprocess.run([
            uv, "tool", "install", "--quiet", "--reinstall-package", "cheshire-skills",
            "--python", "/usr/bin/python3",  # uv's own Pythons are in the home folder
            str(ROOT),
        ], env={**os.environ, "UV_TOOL_BIN_DIR": str(commands),
                "UV_TOOL_DIR": str(commands / "tools")}, check=True)
        env = {**os.environ, "TMPDIR": temp, "PATH": os.pathsep.join([str(commands), *path]),
               "CLAUDE_CODE_EFFORT_LEVEL": EFFORT}
        for tag, runs, baseline in groups:
            if not counts[tag]:
                continue
            with subprocess.Popen([
                claude, "plugin", "eval", ".",
                "--eval-dir", f"plugins/{args.plugin}/evals" if args.plugin else "plugins",
                "--case", args.case, "--tag", tag,
                "--runs", str(runs),
                "--ablation", "with-without" if baseline else "none",
                "--model", args.model, "--judge-model", JUDGE,
                "--max-cost-usd", str(counts[tag] * (runs + baseline) * CEILING),
                "--concurrency", "4",
                "--output-dir", str(RESULTS / f"{started}-{tag}"),
                "--no-publish", "--scaffold",
                "--keep-temp",  # until add_usage has read the transcripts
                "--allow-tools", *ALLOWED,
            ], cwd=ROOT, env=env, stderr=subprocess.PIPE, text=True) as run:
                for line in run.stderr or []:
                    # Where the folders are matters only if they stay.
                    if args.keep_temp or not line.startswith(("  kept temp:", "⚠ kept ")):
                        print(line, end="", file=sys.stderr, flush=True)
            status |= run.returncode
        for file in RESULTS.glob(f"{started}-*/aggregate-result.json"):
            add_usage(file)
    return status


if __name__ == "__main__":
    sys.exit(main())
