"""HDR copies of a catalogue's images, for its live viewer to show on an HDR screen.

A catalogue whose settings have [hdr] names a tool that turns an SDR image into an HDR one,
such as an Ultra HDR JPEG, which a browser shows brighter on an HDR screen and as the image
itself on any other. The catalogue's `hdr` command runs that tool on each stored image
(`make`) and keeps its copy in _cache/, named after the image's content and the command,
so a changed image or command gets a copy of its own:

    _cache/<sha256 of the image>-hdr-<KEY_LENGTH hex digits of the command's sha256><suffix>

When the tool writes nothing, as for an image that is already HDR, a file with that name
and the suffix .none says so, and the tool isn't run on that image again.

The viewer only looks for copies (`Copies`): it never runs the tool. It shows an image's
copy on the image's own page and through its Full size links, served beside the image as
<stem>.hdr<suffix>; grids and thumbnails show the stored image, and an export never uses
the copies.

Only still PNG, JPEG, WebP and AVIF images without transparent pixels, shown as stored
(EXIF orientation 1), get copies: a tool may drop transparency or not follow orientation.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from enum import StrEnum
from functools import lru_cache
from pathlib import Path

from PIL import Image as Pillow

from image_catalog.errors import CatalogError
from image_catalog.layout import CACHE, make_cache
from image_catalog.settings import INPUT, OUTPUT_FOLDER, Hdr
from image_catalog.view.scan import orientation

SOURCES = (".png", ".jpg", ".jpeg", ".webp", ".avif")  # the images that get copies
COPIES = (".jpg", ".jpeg", ".avif", ".png", ".webp")  # what a copy can be, for browsers
NONE = ".none"  # the tool made no copy of the image
SHOWN = ".hdr"  # before a copy's suffix, where the viewer serves it beside its image
KEY_LENGTH = 16
TIMEOUT = 600  # seconds the tool gets for one image
SAID_LINES = 5  # how many of the tool's last lines an error quotes
_FILLED = re.compile(f"{re.escape(INPUT)}|{re.escape(OUTPUT_FOLDER)}")


class Outcome(StrEnum):
    MADE = "made"
    MADE_EARLIER = "made earlier"
    NONE = "none"  # the tool made no copy now, as for an image that is already HDR
    NONE_EARLIER = "none earlier"
    SKIPPED = "skipped"  # the image can't have a copy (`unsuitable`)


@dataclass(frozen=True)
class Result:
    outcome: Outcome
    why: str = ""  # for SKIPPED


def key(hdr: Hdr) -> str:
    """What tells the copies of different commands apart."""
    return hashlib.sha256("\0".join(hdr.command).encode("utf-8")).hexdigest()[:KEY_LENGTH]


def digest(image: Path) -> str:
    """The sha256 of the image's content, read again only when the file changes."""
    stat = image.stat()
    return _digest(str(image), stat.st_size, stat.st_mtime_ns)


@lru_cache(maxsize=4096)
def _digest(path: str, size: int, modified: int) -> str:
    with open(path, "rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def shown_path(image: Path, copy: Path) -> Path:
    """Where the viewer serves the image's copy: beside it, as <stem>.hdr<suffix>."""
    return image.with_name(f"{image.stem}{SHOWN}{copy.suffix}")


class Copies:
    """The HDR copies in a catalogue's _cache/ that the command in its settings made, as
    the viewer finds them for one request: it lists the folder once, and never makes a
    copy. Without [hdr], there are none."""

    def __init__(self, root: Path, hdr: Hdr | None) -> None:
        self.root = root
        self._made: dict[str, str] = {}  # an image's sha256: the name of its copy
        if hdr is None:
            return
        ending = f"-hdr-{key(hdr)}"
        try:
            names = sorted(os.listdir(root / CACHE))
        except OSError:
            return
        for name in names:
            stem, suffix = os.path.splitext(name)
            if suffix in COPIES and stem.endswith(ending) and len(stem) == 64 + len(ending):
                self._made.setdefault(stem[:64], name)

    def copy(self, image: Path) -> Path | None:
        """The image's copy, if one was made from its content as it is now."""
        if not self._made or image.suffix.lower() not in SOURCES:
            return None
        try:
            name = self._made.get(digest(image))
        except OSError:
            return None
        return None if name is None else self.root / CACHE / name

    def shown(self, image: Path) -> Path | None:
        """Where the viewer serves the image's copy, if it has one (`shown_path`)."""
        copy = self.copy(image)
        return None if copy is None else shown_path(image, copy)


def program(hdr: Hdr, settings: Path) -> str:
    """The [hdr] command's program, found on PATH or at its path."""
    found = shutil.which(hdr.command[0])
    if found is None:
        raise CatalogError(f"{hdr.command[0]}, the program of the [hdr] command in "
                           f"{settings}, can't be found: install it, or give its full path.")
    return found


def unsuitable(image: Path) -> str | None:
    """Why the image can't have a copy; None if it can."""
    if image.suffix.lower() not in SOURCES:
        return "only PNG, JPEG, WebP and AVIF images get HDR copies"
    try:
        with Pillow.open(image) as opened:
            if getattr(opened, "is_animated", False):
                return "it is animated"
            if orientation(opened) != 1:
                return "its EXIF orientation turns it, which the tool may not follow"
            if opened.has_transparency_data and _transparent(opened):
                return "it has transparent pixels, which the tool may drop"
    except OSError as error:
        raise CatalogError(f"it can't be read as an image: {error}") from error
    return None


def _transparent(opened: Pillow.Image) -> bool:
    return opened.convert("RGBA").getchannel("A").getextrema()[0] != 255


def make(root: Path, image: Path, hdr: Hdr, tool: str) -> Result:
    """Make the image's copy in _cache/ with the [hdr] command, its program found as `tool`
    (`program`), unless it has one, or the tool made none of it before."""
    why = unsuitable(image)
    if why is not None:
        return Result(Outcome.SKIPPED, why)
    cache = root / CACHE
    name = f"{digest(image)}-hdr-{key(hdr)}"
    if any((cache / (name + suffix)).is_file() for suffix in COPIES):
        return Result(Outcome.MADE_EARLIER)
    if (cache / (name + NONE)).is_file():
        return Result(Outcome.NONE_EARLIER)
    try:
        make_cache(root)
        folder = Path(tempfile.mkdtemp(prefix=".hdr-", dir=cache))
    except OSError as error:
        raise CatalogError(f"{cache} can't be written: {error}") from error
    try:
        made = _run(tool, hdr, image, folder)
        if made is None:
            (cache / (name + NONE)).write_text(
                "The [hdr] command made no copy of this image.\n", encoding="utf-8")
            return Result(Outcome.NONE)
        _check(made, image, hdr.command[0])
        os.replace(made, cache / (name + made.suffix.lower()))
    except OSError as error:
        raise CatalogError(f"its copy can't be kept in {cache}: {error}") from error
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    return Result(Outcome.MADE)


def _run(tool: str, hdr: Hdr, image: Path, folder: Path) -> Path | None:
    """Run the command on the image, and return the file it wrote into `folder`; None if
    it wrote nothing."""
    filled = {INPUT: os.path.abspath(image), OUTPUT_FOLDER: str(folder)}
    words = [tool, *(_FILLED.sub(lambda match: filled[match[0]], word)
                     for word in hdr.command[1:])]
    name = hdr.command[0]
    try:
        done = subprocess.run(words, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=TIMEOUT, check=False)
    except subprocess.TimeoutExpired as error:
        raise CatalogError(f"{name} didn't finish in {TIMEOUT} seconds") from error
    except OSError as error:
        raise CatalogError(f"{name} can't be run: {error}") from error
    if done.returncode != 0:
        said = (done.stderr.strip() or done.stdout.strip()).splitlines()[-SAID_LINES:]
        raise CatalogError(f"{name} stopped with exit status {done.returncode}"
                           + (f": {' / '.join(line.strip() for line in said)}" if said else ""))
    made = sorted(folder.iterdir())
    if not made:
        return None
    if len(made) > 1 or not made[0].is_file():
        raise CatalogError(f"{name} made {', '.join(path.name for path in made)}, where it "
                           "should make one image")
    return made[0]


def _check(copy: Path, image: Path, name: str) -> None:
    """Refuse a copy browsers can't show, or that isn't the image's size."""
    if copy.suffix.lower() not in COPIES:
        raise CatalogError(f"{name} made {copy.name}, where it should make a "
                           f"{', '.join(COPIES)} image")
    try:
        with Pillow.open(image) as opened:
            size = opened.size
        with Pillow.open(copy) as made:
            made.load()
            made_size = made.size
    except OSError as error:
        raise CatalogError(f"{name} made {copy.name}, which can't be read as an image: "
                           f"{error}") from error
    if made_size != size:
        raise CatalogError(f"{name} made {copy.name} at {made_size[0]}×{made_size[1]} "
                           f"pixels, where the image is {size[0]}×{size[1]}")
