"""HDR copies: the [hdr] setting, the hdr commands that make the copies with the tool it
names, and the viewers, which show a copy on an image's own page and through its Full size
links, never run the tool, and never publish a copy."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from book_companion.library.cli import main as library_main
from book_companion.view.app import App as BookApp
from gallery.app import App
from gallery.catalog import GALLERY
from gallery.cli import main
from gallery.export import export
from helpers import gallery_sidecar, make_library, write
from image_catalog.errors import CatalogError
from image_catalog.layout import CACHE
from image_catalog.settings import Hdr, load
from image_catalog.view import hdr
from image_catalog.view.hdr import Copies, Outcome
from image_catalog.view.layouts import BUILT, Layout
from image_catalog.view.scan import ORIENTATION
from image_catalog.view.themes import palette_or_default
from image_catalog.view.web import Request, Response

FAKE = Path(__file__).parent / "fake_hdr.py"
WYRM = "gallery/dragons/ember-wyrm"
IMAGE_PAGE = f"/{WYRM}/pics/ember-wyrm-v01/"
SHOWN = f"/{WYRM}/pics/ember-wyrm-v01.hdr.jpg"  # where the viewer serves v01's copy
SIZE = (64, 32)

Capture = pytest.CaptureFixture[str]


def settings(log: Path, joined: bool = False) -> str:
    """gallery.toml with an [hdr] command that runs fake_hdr.py, logging to `log`; `joined`
    puts {output_folder} inside a longer word."""
    folder = ["--folder={output_folder}"] if joined else ["--folder", "{output_folder}"]
    words = [sys.executable, str(FAKE), *folder, "--log", str(log), "{input}"]
    return "[hdr]\ncommand = [" + ", ".join(f"'{word}'" for word in words) + "]\n"


def picture(path: Path, size: tuple[int, int] = SIZE, mode: str = "RGB",
            shade: int = 50, **options: Any) -> Path:
    """A real image with a gradient, saved by its suffix; images with the same `shade` and
    size have the same pixels."""
    made = Image.new(mode, size)
    width, height = size
    pixels = [((x * 4) % 256, (y * 8) % 256, shade) for y in range(height) for x in range(width)]
    made.putdata([(*pixel, 255) for pixel in pixels] if mode == "RGBA" else pixels)
    path.parent.mkdir(parents=True, exist_ok=True)
    made.save(path, **options)
    return path


def ran(tmp_path: Path) -> list[str]:
    """The images the tool ran on, by their names."""
    log = tmp_path / "tool.log"
    if not log.is_file():
        return []
    return [Path(line).name for line in log.read_text(encoding="utf-8").splitlines()]


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """A gallery with two real PNGs, whose gallery.toml has an [hdr] command."""
    root = tmp_path / "gallery-root"
    pics = root / WYRM / "pics"
    for version, shade in (("v01", 100), ("v02", 200)):
        picture(pics / f"ember-wyrm-{version}.png", shade=shade)
        write(pics / f"ember-wyrm-{version}.prompt.md", gallery_sidecar(f"Ember wyrm {version}"))
    write(root / "gallery.toml", settings(tmp_path / "tool.log"))
    return root


def command(root: Path) -> Hdr:
    found = load(root, GALLERY).hdr
    assert found is not None
    return found


def make(root: Path, image: Path) -> hdr.Result:
    found = command(root)
    return hdr.make(root, image, found, hdr.program(found, root / "gallery.toml"))


def cached(root: Path) -> list[str]:
    return sorted(path.name for path in (root / CACHE).iterdir())


def get(root: Path, url: str, layout: Layout | None = None) -> Response:
    cookie = f"gallery-view-layout={layout}" if layout is not None else None
    return App(root).handle(Request.parse("GET", url, cookie))


def page(root: Path, url: str, layout: Layout | None = None) -> str:
    response = get(root, url, layout)
    assert response.status == 200, url
    return response.body.decode()


# The setting


@pytest.mark.parametrize(("text", "error"), [
    ("[hdr]\ncommand = []\n", "hdr.command: .*at least 1 item"),
    ('[hdr]\ncommand = "tool {input} {output_folder}"\n', "hdr.command"),
    ('[hdr]\ncommand = ["{input}", "{output_folder}"]\n',
     "hdr.command: its first word must be the program"),
    ('[hdr]\ncommand = [" ", "{input}", "{output_folder}"]\n',
     "hdr.command: its first word must be the program"),
    ('[hdr]\ncommand = ["tool", "{output_folder}"]\n',
     r"hdr.command: its arguments must have \{input\}"),
    ('[hdr]\ncommand = ["tool", "{input}"]\n',
     r"hdr.command: its arguments must have \{output_folder\}"),
    ("[hdr]\n", "hdr.command: Field required"),
    ('[hdr]\ncommand = ["tool", "{input}", "{output_folder}"]\njobs = 2\n', "hdr.jobs"),
])
def test_a_bad_hdr_command_is_refused(tmp_path: Path, text: str, error: str) -> None:
    write(tmp_path / "gallery.toml", text)
    with pytest.raises(CatalogError, match=r"gallery\.toml has a setting the tools can't use: "
                                           + error):
        load(tmp_path, GALLERY)


def test_without_hdr_there_is_no_command(tmp_path: Path) -> None:
    assert load(tmp_path, GALLERY).hdr is None
    write(tmp_path / "gallery.toml", '[images]\nformat = "avif"\n')
    assert load(tmp_path, GALLERY).hdr is None


def test_a_missing_program_is_named_with_the_settings_file(tmp_path: Path) -> None:
    missing = Hdr(command=("no-such-hdr-tool", "{input}", "{output_folder}"))
    with pytest.raises(CatalogError, match="no-such-hdr-tool, the program of the .hdr. "
                                           "command in .*gallery.toml, can't be found"):
        hdr.program(missing, tmp_path / "gallery.toml")


# Making copies


def test_a_copy_is_kept_in_the_cache_by_the_images_content_and_the_command(
        root: Path, tmp_path: Path) -> None:
    image = root / WYRM / "pics" / "ember-wyrm-v01.png"
    assert make(root, image) == hdr.Result(Outcome.MADE)
    name = f"{hdr.digest(image)}-hdr-{hdr.key(command(root))}.jpg"
    assert cached(root) == [".gitignore", name]  # and no temporary folder is left
    with Image.open(root / CACHE / name) as copy:
        assert copy.size == SIZE
    assert make(root, image) == hdr.Result(Outcome.MADE_EARLIER)
    assert ran(tmp_path) == ["ember-wyrm-v01.png"]  # once


def test_a_changed_image_or_command_gets_a_copy_of_its_own(root: Path, tmp_path: Path) -> None:
    image = root / WYRM / "pics" / "ember-wyrm-v01.png"
    make(root, image)
    picture(image, size=(80, 40))
    assert make(root, image).outcome == Outcome.MADE
    write(root / "gallery.toml", settings(tmp_path / "tool.log", joined=True))
    assert make(root, image).outcome == Outcome.MADE
    assert len([name for name in cached(root) if name.endswith(".jpg")]) == 3
    assert ran(tmp_path) == ["ember-wyrm-v01.png"] * 3


def test_when_the_tool_makes_nothing_it_isnt_asked_again(root: Path, tmp_path: Path) -> None:
    image = picture(root / WYRM / "pics" / "ember-wyrm-nothing.png")
    assert make(root, image).outcome == Outcome.NONE
    assert [name for name in cached(root) if name.endswith(hdr.NONE)]
    assert make(root, image).outcome == Outcome.NONE_EARLIER
    assert ran(tmp_path) == ["ember-wyrm-nothing.png"]
    assert Copies(root, command(root)).copy(image) is None


@pytest.mark.parametrize(("name", "error"), [
    ("ember-wyrm-fail", "stopped with exit status 3: first problem / the tool broke"),
    ("ember-wyrm-two", "made ember-wyrm-two gain map.jpg, ember-wyrm-two hdr.jpg, where it "
                       "should make one image"),
    ("ember-wyrm-small", r"made ember-wyrm-small hdr.jpg at 32×16 pixels, where the image is "
                         r"64×32"),
    ("ember-wyrm-text", "made ember-wyrm-text hdr.jpg, which can't be read as an image"),
])
def test_a_tool_that_fails_or_makes_a_wrong_copy_leaves_no_copy(root: Path, name: str,
                                                                 error: str) -> None:
    image = picture(root / WYRM / "pics" / f"{name}.png")
    with pytest.raises(CatalogError, match=error):
        make(root, image)
    assert cached(root) == [".gitignore"]


def test_images_a_tool_may_get_wrong_are_skipped(root: Path, tmp_path: Path) -> None:
    pics = root / WYRM / "pics"
    transparent = picture(pics / "clear.png", mode="RGBA")
    with Image.open(transparent) as opened:
        holed = opened.copy()
    holed.putpixel((0, 0), (0, 0, 0, 0))
    holed.save(transparent)
    turned = Image.Exif()
    turned[ORIENTATION] = 6
    skipped = {
        transparent: "it has transparent pixels",
        picture(pics / "turned.jpg", exif=turned): "its EXIF orientation turns it",
        picture(pics / "moving.gif"): "only PNG, JPEG, WebP and AVIF images get HDR copies",
    }
    for image, why in skipped.items():
        result = make(root, image)
        assert result.outcome == Outcome.SKIPPED, image
        assert why in result.why
    assert make(root, picture(pics / "opaque.png", mode="RGBA")).outcome == Outcome.MADE
    assert ran(tmp_path) == ["opaque.png"]


def test_copies_are_found_only_for_the_image_and_command_they_were_made_from(
        root: Path) -> None:
    image = root / WYRM / "pics" / "ember-wyrm-v01.png"
    other = root / WYRM / "pics" / "ember-wyrm-v02.png"
    make(root, image)
    copies = Copies(root, command(root))
    found = copies.copy(image)
    assert found is not None and found.parent == root / CACHE
    assert copies.shown(image) == image.with_name("ember-wyrm-v01.hdr.jpg")
    assert copies.copy(other) is None
    assert Copies(root, None).copy(image) is None
    changed = Hdr(command=(*command(root).command, "--extra"))
    assert Copies(root, changed).copy(image) is None
    picture(image, size=(80, 40))
    assert Copies(root, command(root)).copy(image) is None


# The commands


def test_gallery_hdr_makes_every_missing_copy(root: Path, tmp_path: Path,
                                              capsys: Capture) -> None:
    assert main(["hdr", str(root)]) == 0
    out = capsys.readouterr().out
    assert "ember-wyrm-v01.png: made" in out and "ember-wyrm-v02.png: made" in out
    assert "HDR copies of 2 images: 2 made, 0 made earlier" in out
    assert main(["hdr", str(root)]) == 0
    out = capsys.readouterr().out
    assert ": made" not in out
    assert "2 images: 0 made, 2 made earlier, 0 without a copy from the tool, 0 skipped, " \
           "0 failed." in out
    assert sorted(ran(tmp_path)) == ["ember-wyrm-v01.png", "ember-wyrm-v02.png"]


def test_gallery_hdr_goes_on_after_an_image_fails(root: Path, capsys: Capture) -> None:
    picture(root / WYRM / "pics" / "ember-wyrm-fail.png")
    assert main(["hdr", str(root)]) == 1
    out = capsys.readouterr().out
    assert "ember-wyrm-fail.png: failed: " in out and "exit status 3" in out
    assert "2 made" in out and "1 failed." in out


@pytest.mark.parametrize(("text", "error"), [
    ("[images]\n", "gallery.toml has no [hdr] command; see gallery hdr --help."),
    ('[hdr]\ncommand = ["no-such-hdr-tool", "{input}", "{output_folder}"]\n',
     "no-such-hdr-tool, the program of the [hdr] command"),
    ('[hdr]\ncommand = ["tool"]\n', "has a setting the tools can't use"),
])
def test_gallery_hdr_needs_a_command_it_can_run(root: Path, text: str, error: str,
                                                capsys: Capture) -> None:
    write(root / "gallery.toml", text)
    assert main(["hdr", str(root)]) == 2
    assert error in capsys.readouterr().err
    assert not (root / CACHE).exists()


def test_gallery_hdr_needs_a_gallery(tmp_path: Path, capsys: Capture) -> None:
    assert main(["hdr", str(tmp_path)]) == 2
    assert "has no gallery/ folder. Run gallery hdr in your gallery folder" in \
        capsys.readouterr().err


def test_book_library_hdr_makes_the_librarys_copies(tmp_path: Path, capsys: Capture) -> None:
    root = make_library(tmp_path / "library")
    picture(root / "books/jane-doe/night-saga/characters/mira-vale/pics/mira-portrait-v01.png")
    write(root / "library.toml", settings(tmp_path / "tool.log"))
    assert library_main(["hdr", str(root)]) == 0
    assert "mira-portrait-v01.png: made" in capsys.readouterr().out
    assert ran(tmp_path) == ["mira-portrait-v01.png"]


# The viewers


@pytest.mark.parametrize("layout", BUILT)
def test_an_images_own_page_shows_its_copy_and_grids_the_image(root: Path, tmp_path: Path,
                                                               layout: Layout) -> None:
    main(["hdr", str(root)])
    before = ran(tmp_path)
    shown = page(root, IMAGE_PAGE, layout)
    assert f'src="{SHOWN}"' in shown or f'href="{SHOWN}"' in shown
    for url in ("/", "/all/", "/gallery/dragons/"):
        assert ".hdr." not in page(root, url, layout), url
    assert ran(tmp_path) == before  # the viewer never runs the tool


def test_the_stage_and_the_full_size_link_open_the_copy(root: Path) -> None:
    main(["hdr", str(root)])
    shown = page(root, IMAGE_PAGE, Layout.WALL)
    assert f'class="shown" src="{SHOWN}"' in shown
    assert f'href="{SHOWN}" aria-label="Open the full-size image"' in shown


def test_the_viewer_serves_the_copy_beside_the_image(root: Path) -> None:
    main(["hdr", str(root)])
    response = get(root, SHOWN)
    assert response.status == 200
    assert response.content_type == "image/jpeg"
    image = root / WYRM / "pics" / "ember-wyrm-v01.png"
    copy = Copies(root, command(root)).copy(image)
    assert copy is not None and response.body == copy.read_bytes()


def test_without_hdr_the_viewer_shows_no_copies(root: Path) -> None:
    main(["hdr", str(root)])
    write(root / "gallery.toml", "[images]\n")
    assert ".hdr." not in page(root, IMAGE_PAGE)
    assert get(root, SHOWN).status == 404


def test_an_image_without_a_copy_is_shown_itself(root: Path) -> None:
    assert ".hdr." not in page(root, IMAGE_PAGE)
    assert get(root, SHOWN).status == 404


def test_book_view_shows_a_pictures_copy(tmp_path: Path) -> None:
    root = make_library(tmp_path / "library")
    pics = root / "books/jane-doe/night-saga/characters/mira-vale/pics"
    picture(pics / "mira-portrait-v01.png")
    write(root / "library.toml", settings(tmp_path / "tool.log"))
    library_main(["hdr", str(root)])
    shown = "/books/jane-doe/night-saga/characters/mira-vale/pics/mira-portrait-v01.hdr.jpg"
    app = BookApp(root)
    html = app.handle(Request.parse("GET", shown.removesuffix(".hdr.jpg") + "/")).body.decode()
    assert f'src="{shown}"' in html
    assert app.handle(Request.parse("GET", shown)).status == 200
    assert ".hdr." not in app.handle(Request.parse("GET", "/")).body.decode()


def test_an_export_never_publishes_a_copy(root: Path, tmp_path: Path) -> None:
    main(["hdr", str(root)])
    palette = palette_or_default(None)
    export(root, tmp_path / "with", palette)
    write(root / "gallery.toml", "[images]\n")
    export(root, tmp_path / "without", palette)

    def tree(folder: Path) -> dict[str, bytes]:
        return {path.relative_to(folder).as_posix(): path.read_bytes()
                for path in folder.rglob("*") if path.is_file()}

    published = tree(tmp_path / "with")
    assert published == tree(tmp_path / "without")
    assert not any(".hdr." in name for name in published)
    assert not any(b".hdr." in body for body in published.values())
