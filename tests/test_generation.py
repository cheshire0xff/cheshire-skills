"""What the image-tools commands that run an image generator share."""

from pathlib import Path

import pytest

from image_making import generation
from image_making.generation import GenerationError


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_read_prompt_keeps_the_exact_text(tmp_path: Path, encoding: str) -> None:
    prompt_file = tmp_path / "prompt.txt"
    prompt_file.write_text("One – “two”.\n\nThree.\n", encoding=encoding)
    assert generation.read_prompt(prompt_file) == "One – “two”.\n\nThree."


def test_read_prompt_refuses_an_empty_file(tmp_path: Path) -> None:
    prompt_file = tmp_path / "prompt.txt"
    prompt_file.write_text(" \n", encoding="utf-8")
    with pytest.raises(GenerationError, match="is empty"):
        generation.read_prompt(prompt_file)


def test_check_references_needs_real_files_and_not_too_many(tmp_path: Path) -> None:
    picture = tmp_path / "picture.png"
    picture.touch()
    generation.check_references([picture] * 3, 3)
    with pytest.raises(GenerationError, match="at most 3"):
        generation.check_references([picture] * 4, 3)
    with pytest.raises(GenerationError, match="isn't a file"):
        generation.check_references([tmp_path / "missing.png"], 3)


def test_taken_finds_the_name_with_any_image_extension(tmp_path: Path) -> None:
    assert generation.taken(tmp_path / "image.png") is None
    (tmp_path / "image.jpg").touch()
    (tmp_path / "image.txt").touch()
    assert generation.taken(tmp_path / "image.png") == tmp_path / "image.jpg"


def test_environment_without_leaves_out_the_names_in_any_case(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SECRET_KEY", "x")
    monkeypatch.setenv("KEPT", "yes")
    environment = generation.environment_without(frozenset({"SECRET_KEY"}))
    assert environment["KEPT"] == "yes"
    assert "SECRET_KEY" not in environment


def test_save_copy_is_exact_and_never_overwrites(tmp_path: Path) -> None:
    source, output = tmp_path / "source.png", tmp_path / "image.png"
    source.write_bytes(b"\x89PNG\r\n\x1a\n")

    generation.save_copy(source, output)
    assert output.read_bytes() == source.read_bytes()

    with pytest.raises(FileExistsError):
        generation.save_copy(source, output)
