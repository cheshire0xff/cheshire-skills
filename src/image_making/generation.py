"""What the image-tools commands that run an image generator share: reading the prompt,
checking the files before any of the user's limits are used, and saving an exact copy of
the image."""

from __future__ import annotations

import filecmp
import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from image_making import IMAGE_SUFFIXES
from image_making.prompt_check import Used


class GenerationError(Exception):
    """The image couldn't be made or saved."""


@dataclass(frozen=True)
class Made:
    saved: Path  # the copy, where the user wanted it
    original: Path  # the generator's own file, which it keeps
    used: Used  # the prompts its image tool reports using


def read_prompt(prompt_file: Path) -> str:
    # PowerShell can start a file with a byte order mark, which isn't part of the prompt.
    prompt = prompt_file.read_text(encoding="utf-8-sig").strip()
    if not prompt:
        raise GenerationError(f"{prompt_file} is empty")
    return prompt


def taken(output: Path) -> Path | None:
    """A file already using the output's name, with any image extension."""
    return next((path for suffix in sorted(IMAGE_SUFFIXES)
                 if (path := output.with_suffix(suffix)).exists()), None)


def check_references(references: list[Path], maximum: int) -> None:
    if len(references) > maximum:
        raise GenerationError(f"there can be at most {maximum} reference images")
    for reference in references:
        if not reference.is_file():
            raise GenerationError(f"{reference} isn't a file")


def environment_without(names: frozenset[str]) -> dict[str, str]:
    """The environment without these variables, such as API keys a tool could charge to."""
    return {name: value for name, value in os.environ.items() if name.upper() not in names}


def save_copy(source: Path, output: Path) -> None:
    """Copy the image unchanged, without overwriting anything."""
    with source.open("rb") as image, output.open("xb") as file:
        shutil.copyfileobj(image, file)
    if not filecmp.cmp(source, output, shallow=False):
        raise GenerationError(f"{output} isn't an exact copy of {source}")
