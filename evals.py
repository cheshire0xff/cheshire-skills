"""Run the skills' evals: send Claude requests a user might make, with this checkout's
plugins, and check what it does. README.md explains them, under "Evals"."""

from __future__ import annotations

import argparse
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from fnmatch import fnmatch
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# Always the same models, so that scores from different days compare. The judge reads the
# answers for the checks that need judgment.
MODEL = "claude-opus-5-6"
JUDGE = "claude-haiku-5-5"
CEILING = 1.0  # US dollars per session, at list price
FULL_RUNS = 3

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

    # (tag, runs with the plugin, runs without it). The trigger cases only check which
    # skill starts, and without the plugins none can.
    groups = [("trigger", FULL_RUNS, 0), ("answer", FULL_RUNS, FULL_RUNS)] if args.full else [
        ("trigger", 1, 0), ("answer", 1, 0)]
    counts = {tag: sum(tag in tags(case) for case in chosen) for tag, _, _ in groups}
    sessions = sum(counts[tag] * (runs + baseline) for tag, runs, baseline in groups)
    print(f"Cases: {', '.join(case.name for case in chosen)}\n"
          f"Claude sessions to start: {sessions}, with {args.model}", flush=True)

    # The sandbox around Claude's commands hides the home folder and /mnt, and makes /tmp
    # read-only, but shows the folders on the PATH. So this folder holds the sessions' own
    # folders, and this checkout's commands with everything they need. Its path is short
    # because the sandbox can't use a socket whose path is longer than 107 characters.
    status = 0
    with tempfile.TemporaryDirectory(
            prefix=".evals-", dir=Path.home(), delete=not args.keep_temp) as temp:
        commands = Path(temp, "commands")
        subprocess.run([
            uv, "tool", "install", "--quiet", "--reinstall-package", "cheshire-skills",
            "--python", "/usr/bin/python3",  # uv's own Pythons are in the home folder
            str(ROOT),
        ], env={**os.environ, "UV_TOOL_BIN_DIR": str(commands),
                "UV_TOOL_DIR": str(commands / "tools")}, check=True)
        env = {**os.environ, "TMPDIR": temp, "PATH": os.pathsep.join([str(commands), *path])}
        for tag, runs, baseline in groups:
            if not counts[tag]:
                continue
            results = ROOT / "eval-results" / f"{datetime.now():%Y-%m-%dT%H-%M-%S}-{tag}"
            status |= subprocess.run([
                claude, "plugin", "eval", ".",
                "--eval-dir", f"plugins/{args.plugin}/evals" if args.plugin else "plugins",
                "--case", args.case, "--tag", tag,
                "--runs", str(runs),
                "--ablation", "with-without" if baseline else "none",
                "--model", args.model, "--judge-model", JUDGE,
                "--max-cost-usd", str(counts[tag] * (runs + baseline) * CEILING),
                "--concurrency", "4",
                "--output-dir", str(results),
                "--no-publish", "--scaffold", *(["--keep-temp"] if args.keep_temp else []),
                "--allow-tools", *ALLOWED,
            ], cwd=ROOT, env=env).returncode
    return status


if __name__ == "__main__":
    sys.exit(main())
