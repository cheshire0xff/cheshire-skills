"""Run the skills' evals: send Claude requests a user might make, with this checkout's
plugins, and check what it does. README.md explains them, under "Evals"."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from datetime import datetime
from fnmatch import fnmatch
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODEL = "claude-opus-5-6"  # always the same one, so scores from different days compare
CEILING = 0.5  # US dollars per session, at list price; one costs about $0.10 to $0.25


def main(argv: list[str] | None = None) -> int:
    cases = sorted(prompt.parent for prompt in ROOT.glob("plugins/*/evals/*/prompt.md"))
    plugins = sorted({case.parents[1].name for case in cases})
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plugin", nargs="?", choices=plugins,
                        help="run only this plugin's cases (default: every plugin's)")
    parser.add_argument("--case", default="*", metavar="NAME",
                        help='run only the cases with this name, such as "picture-*"')
    parser.add_argument("--full", action="store_true",
                        help="run each case three times instead of once")
    parser.add_argument("--model", default=MODEL,
                        help="the model to run them with (default: %(default)s)")
    args = parser.parse_args(argv)

    chosen = [case for case in cases
              if args.plugin in (None, case.parents[1].name) and fnmatch(case.name, args.case)]
    if not chosen:
        parser.error("no case matches")
    claude = shutil.which("claude")
    if claude is None:
        parser.error("the claude command isn't on your PATH; install Claude Code first")

    runs = 3 if args.full else 1
    sessions = len(chosen) * runs
    print(f"Cases: {', '.join(case.name for case in chosen)}\n"
          f"Claude sessions to start: {sessions}, with {args.model}", flush=True)
    return subprocess.run([
        claude, "plugin", "eval", ".",
        "--eval-dir", f"plugins/{args.plugin}/evals" if args.plugin else "plugins",
        "--case", args.case,
        "--runs", str(runs),
        "--ablation", "none",  # without the plugins, no skill could start
        "--model", args.model,
        "--max-cost-usd", str(sessions * CEILING),
        "--concurrency", "4",
        "--output-dir", str(ROOT / "eval-results" / f"{datetime.now():%Y-%m-%dT%H-%M-%S}"),
        "--trust-plugin", "--no-publish",
    ], cwd=ROOT).returncode


if __name__ == "__main__":
    sys.exit(main())
