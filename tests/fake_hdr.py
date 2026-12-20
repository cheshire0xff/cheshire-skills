"""A stand-in for an SDR-to-HDR tool, for the tests of HDR copies:

    python fake_hdr.py --folder FOLDER [--log LOG] IMAGE

It writes FOLDER/<stem> hdr.jpg, a JPEG at the image's size, unless the image's name says
otherwise: -nothing writes nothing, -fail exits with status 3, -two writes two images,
-small writes one at half the size and -text writes text named .jpg. With --log, it first
adds the image's path to LOG, so a test can tell whether it ran.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--log", type=Path)
    parser.add_argument("image", type=Path)
    args = parser.parse_args()
    if args.log is not None:
        with args.log.open("a", encoding="utf-8") as log:
            log.write(f"{args.image}\n")
    stem = args.image.stem
    if "-fail" in stem:
        print("working on it")
        print("first problem\nthe tool broke", file=sys.stderr)
        return 3
    if "-nothing" in stem:
        return 0
    out = args.folder / f"{stem} hdr.jpg"
    if "-text" in stem:
        out.write_text("not an image", encoding="utf-8")
        return 0
    with Image.open(args.image) as opened:
        picture = opened.convert("RGB")
    if "-small" in stem:
        picture = picture.resize((picture.width // 2, picture.height // 2))
    picture.save(out, "JPEG", quality=90)
    if "-two" in stem:
        picture.save(args.folder / f"{stem} gain map.jpg", "JPEG")
    return 0


if __name__ == "__main__":
    sys.exit(main())
