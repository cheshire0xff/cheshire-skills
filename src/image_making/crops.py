"""image-tools crops: put crops of several pictures side by side, all at one height, in one
new picture, such as a reference picture of a character from a few screenshots.

Give each crop as PICTURE:LEFT,TOP,RIGHT,BOTTOM in pixels, or PICTURE alone for the whole
picture. They follow the order they are given in. The pictures aren't changed.
"""

import argparse
import re
import sys
from pathlib import Path

from PIL import Image, ImageOps

HEIGHT = 1080
GAP = 16
BACKGROUND = (20, 20, 24)
BOX = re.compile(r"(\d+),(\d+),(\d+),(\d+)")


def parse_crop(spec: str) -> tuple[Path, tuple[int, int, int, int] | None]:
    """Split PICTURE:LEFT,TOP,RIGHT,BOTTOM; a path's own colons, as in C:/, stay in it."""
    path, separator, box = spec.rpartition(":")
    match = BOX.fullmatch(box) if separator else None
    if not match:
        return Path(spec), None
    left, top, right, bottom = (int(number) for number in match.groups())
    if right <= left or bottom <= top:
        raise ValueError(f"{spec}: the right and bottom edges must be past the left and top")
    return Path(path), (left, top, right, bottom)


def load_crop(path: Path, box: tuple[int, int, int, int] | None, height: int) -> Image.Image:
    with Image.open(path) as image:
        picture = ImageOps.exif_transpose(image).convert("RGB")
    if box:
        if box[2] > picture.width or box[3] > picture.height:
            raise ValueError(f"{path}: the crop goes past its {picture.width}x{picture.height}")
        picture = picture.crop(box)
    width = round(picture.width * height / picture.height)
    return picture.resize((width, height), Image.Resampling.LANCZOS)


def make_crops(crops: list[tuple[Path, tuple[int, int, int, int] | None]],
               height: int = HEIGHT) -> Image.Image:
    """Return the crops side by side, each scaled to the same height."""
    panels = [load_crop(path, box, height) for path, box in crops]
    width = sum(panel.width for panel in panels) + GAP * (len(panels) - 1)
    picture = Image.new("RGB", (width, height), BACKGROUND)
    x = 0
    for panel in panels:
        picture.paste(panel, (x, 0))
        x += panel.width + GAP
    return picture


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("crops", nargs="+", metavar="PICTURE[:LEFT,TOP,RIGHT,BOTTOM]",
                        help="the pictures, each with an optional crop, in order")
    parser.add_argument(
        "--output", required=True, type=Path, help="a new .png file to save the picture to"
    )
    parser.add_argument("--height", type=int, default=HEIGHT,
                        help=f"the height of every crop in pixels (default {HEIGHT})")


def run_command(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    output: Path = args.output
    try:
        if output.suffix != ".png":
            raise ValueError("the output file must end in .png")
        if args.height < 1:
            raise ValueError("the height must be at least 1 pixel")
        picture = make_crops([parse_crop(spec) for spec in args.crops], args.height)
        with output.open("xb") as file:
            picture.save(file, "PNG")
    except (OSError, ValueError) as error:
        print(f"No picture saved: {error}", file=sys.stderr)
        return 1
    print(f"Saved: {output} ({picture.width}x{picture.height})")
    return 0
