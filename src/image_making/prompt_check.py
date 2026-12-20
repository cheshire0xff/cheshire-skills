"""Whether the image tool got the prompt that was sent, and how it differs if not.

A command that runs an image generator finds, in the generator's own logs, the prompt its
image tool reports using each time it was called, and prints what `report` says about
them. A difference is only a warning, since the image is made by then. The warning shows
the differences line by line, so they can be watched over time.
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass

UNCHANGED = "Prompt check: the image tool got the prompt unchanged."


@dataclass(frozen=True)
class Used:
    """The prompts the image tool reports using, or why they couldn't be found."""

    prompts: list[str]
    problem: str = ""  # why there are no prompts


def normalized(prompt: str) -> str:
    """The prompt without what doesn't change it: its line endings, and space at its start
    and end."""
    return prompt.replace("\r\n", "\n").strip()


def differences(sent: str, used: str) -> list[str]:
    """How the prompt the image tool used differs from the one sent, as the lines of a
    unified diff; none if they are the same."""
    sent, used = normalized(sent), normalized(used)
    if sent == used:
        return []
    return list(difflib.unified_diff(sent.splitlines(), used.splitlines(), "sent",
                                     "image tool", n=1, lineterm=""))


def report(sent: str, used: Used) -> str:
    """What to print about the prompts the image tool used."""
    if not used.prompts:
        return f"Warning: the prompt couldn't be checked: {used.problem}"
    calls = len(used.prompts)
    lines: list[str] = []
    for number, prompt in enumerate(used.prompts, start=1):
        if found := differences(sent, prompt):
            which = f" in call {number} of {calls}" if calls > 1 else ""
            lines.append(f"Warning: the image tool got a different prompt{which} than the "
                         "one sent. How it differs:")
            lines += found
    return "\n".join(lines) or UNCHANGED
