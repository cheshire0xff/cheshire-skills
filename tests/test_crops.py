"""image-tools crops: crops of several pictures side by side."""

from pathlib import Path

import pytest
from PIL import Image

from image_making import cli, crops


@pytest.fixture
def pictures(tmp_path: Path) -> list[Path]:
    """A picture with a red left half and a blue right half, and a plain green one."""
    halves = tmp_path / "halves.png"
    image = Image.new("RGB", (400, 200), "red")
    image.paste((0, 0, 255), (200, 0, 400, 200))
    image.save(halves)
    green = tmp_path / "green.png"
    Image.new("RGB", (100, 200), (0, 255, 0)).save(green)
    return [halves, green]


def test_parse_crop_keeps_a_drive_letter_in_the_path() -> None:
    shot = "C:/shots/a.png"
    assert crops.parse_crop(f"{shot}:10,20,30,40") == (Path(shot), (10, 20, 30, 40))
    assert crops.parse_crop(shot) == (Path(shot), None)
    with pytest.raises(ValueError):
        crops.parse_crop("a.png:30,20,10,40")


def test_make_crops_puts_them_side_by_side_at_one_height(pictures: list[Path]) -> None:
    halves, green = pictures
    picture = crops.make_crops([(halves, (200, 0, 400, 200)), (green, None)], height=100)
    # The blue half, 200x200, at 100 high is 100 wide; the green one, 100x200, is 50 wide.
    assert picture.size == (100 + crops.GAP + 50, 100)
    assert picture.getpixel((50, 50)) == (0, 0, 255)
    assert picture.getpixel((100 + crops.GAP // 2, 50)) == crops.BACKGROUND
    assert picture.getpixel((100 + crops.GAP + 25, 50)) == (0, 255, 0)


def test_a_crop_past_the_picture_is_refused(pictures: list[Path]) -> None:
    with pytest.raises(ValueError):
        crops.make_crops([(pictures[0], (0, 0, 500, 200))])


def test_main_saves_a_png_and_never_overwrites(
    pictures: list[Path],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    output = tmp_path / "sheet.png"
    before = [path.read_bytes() for path in pictures]
    arguments = [f"{pictures[0]}:0,0,200,200", str(pictures[1]), "--output", str(output),
                 "--height", "100"]

    assert cli.main(["crops", *arguments]) == 0
    assert capsys.readouterr().out.splitlines() == [f"Saved: {output} (166x100)"]
    with Image.open(output) as picture:
        assert picture.format == "PNG"
        assert picture.getpixel((50, 50)) == (255, 0, 0)
    assert [path.read_bytes() for path in pictures] == before

    saved = output.read_bytes()
    assert cli.main(["crops", *arguments]) == 1
    assert output.read_bytes() == saved
    assert cli.main(["crops", str(pictures[1]), "--output", str(tmp_path / "sheet.jpg")]) == 1
