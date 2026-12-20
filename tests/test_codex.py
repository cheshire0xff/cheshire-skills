"""image-tools codex. Codex itself is never run here."""

import json
import shutil
import subprocess
from pathlib import Path
from uuid import UUID

import pytest
from PIL import Image

from image_making import cli, codex
from image_making.codex import Run
from image_making.generation import GenerationError, Made
from image_making.prompt_check import UNCHANGED, Used

THREAD_ID = UUID("00000000-0000-4000-8000-000000000001")


@pytest.fixture
def prompt_file(tmp_path: Path) -> Path:
    path = tmp_path / "prompt.txt"
    path.write_text("A portrait.\n", encoding="utf-8")
    return path


def write_session_log(home: Path, *prompts: str, thread_id: UUID = THREAD_ID) -> Path:
    """A session log as Codex writes it, with an image from the image tool for each prompt."""
    folder = home / "sessions" / "2026" / "12" / "19"
    folder.mkdir(parents=True, exist_ok=True)
    log = folder / f"rollout-2026-12-19T01-37-30-{thread_id}.jsonl"
    lines = [{"type": "event_msg", "payload": {"type": "item_completed", "item": {
        "type": "UserMessage", "content": [{"type": "text", "text": "image_gen.generation"}]}}}]
    lines += [{"type": "event_msg", "payload": {"type": "item_completed", "item": {
        "type": "Extension", "kind": "image_gen.generation", "status": "completed",
        "revisedPrompt": prompt}}} for prompt in prompts]
    log.write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")
    return log


def test_build_request_has_the_exact_prompt() -> None:
    request = codex.build_request("A portrait in {braces}.", 0)
    assert request.endswith("<prompt>\nA portrait in {braces}.\n</prompt>\n")
    assert codex.NO_REFERENCES in request
    assert "num_last_images_to_include" not in request


def test_build_request_passes_every_reference_to_the_image_tool() -> None:
    request = codex.build_request("A portrait.", 2)
    assert "Set num_last_images_to_include to 2, and leave out" in request
    assert codex.NO_REFERENCES not in request


def test_check_output_needs_a_new_png_in_a_folder(tmp_path: Path) -> None:
    codex.check_output(tmp_path / "image.png")
    with pytest.raises(GenerationError, match=r"must end in \.png"):
        codex.check_output(tmp_path / "image.jpg")
    with pytest.raises(GenerationError, match="isn't a folder"):
        codex.check_output(tmp_path / "missing" / "image.png")
    (tmp_path / "image.png").touch()
    with pytest.raises(GenerationError, match="already exists"):
        codex.check_output(tmp_path / "image.png")


def test_generate_takes_up_to_five_references(
    prompt_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail() -> Path:
        pytest.fail("looked for Codex with too many references")

    monkeypatch.setattr(codex, "find_codex", fail)
    with pytest.raises(GenerationError, match="at most 5"):
        codex.generate("A portrait.", prompt_file.with_name("image.png"), [prompt_file] * 6)


def test_environment_leaves_out_api_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "x")
    monkeypatch.setenv("CODEX_API_KEY", "x")
    monkeypatch.setenv("KEPT", "yes")
    environment = codex.environment()
    assert environment["KEPT"] == "yes"
    assert not codex.API_KEY_VARIABLES & environment.keys()


def test_find_codex_says_when_it_is_not_installed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: None)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    with pytest.raises(GenerationError, match="Codex isn't installed"):
        codex.find_codex()


def test_check_login_says_when_it_is_not_signed_in(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(command: list[str], **options: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(command, 1, "", "Not logged in")

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(GenerationError, match="isn't signed in with ChatGPT"):
        codex.check_login(Path("codex"))


def test_check_login_says_when_codex_does_not_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(command: list[str], **options: object) -> subprocess.CompletedProcess[str]:
        raise subprocess.TimeoutExpired(command, 30)

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(GenerationError, match="too long to say if it's signed in"):
        codex.check_login(Path("codex"))


@pytest.mark.parametrize(("signed_in", "exit_code"), [(True, 0), (False, 1)])
def test_check_makes_no_image(
    monkeypatch: pytest.MonkeyPatch, signed_in: bool, exit_code: int
) -> None:
    def check_login(codex: Path) -> None:
        if not signed_in:
            raise GenerationError("Codex isn't signed in with ChatGPT")

    def fail(prompt: str, output: Path, references: list[Path]) -> Path:
        pytest.fail("made an image during the check")

    monkeypatch.setattr(codex, "find_codex", lambda: Path("codex"))
    monkeypatch.setattr(codex, "check_login", check_login)
    monkeypatch.setattr(codex, "generate", fail)
    assert cli.main(["codex", "--check"]) == exit_code


@pytest.mark.parametrize("arguments", [[], ["prompt.txt"], ["--output", "image.png"]])
def test_an_image_needs_a_prompt_and_an_output(
    monkeypatch: pytest.MonkeyPatch, arguments: list[str]
) -> None:
    with pytest.raises(SystemExit) as error:
        cli.main(["codex", *arguments])
    assert error.value.code == 2


def test_codex_command_is_read_only_and_reads_the_request_from_stdin() -> None:
    command = codex.codex_command(
        Path("codex"), Path("work"), Path("last.txt"), [Path("a.png"), Path("b.png")]
    )
    assert command[command.index("--sandbox") + 1] == "read-only"
    assert command[-3:] == ["--image=a.png", "--image=b.png", "-"]


def test_run_codex_sends_the_exact_prompt_and_hides_file_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    reference = tmp_path / "original-name.png"
    reference.write_bytes(b"image")

    def fake_run(
        command: list[str], *, input: bytes, **options: object
    ) -> subprocess.CompletedProcess[bytes]:
        copy = Path(command[-2].removeprefix("--image="))
        assert (copy.name, copy.read_bytes()) == ("reference-1.png", b"image")
        assert b"<prompt>\nOne.\n\nTwo.\n</prompt>" in input
        assert b"num_last_images_to_include to 1" in input
        assert b"original-name" not in input
        Path(command[command.index("-o") + 1]).write_text("done\n", encoding="utf-8")
        events = f'{{"type":"thread.started","thread_id":"{THREAD_ID}"}}\n'
        return subprocess.CompletedProcess(command, 0, events.encode(), b"")

    monkeypatch.setattr(subprocess, "run", fake_run)
    run = codex.run_codex(Path("codex"), "One.\n\nTwo.", [reference])
    assert run == Run(THREAD_ID, "done")


def test_run_codex_gives_an_avif_reference_as_a_png(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Whether Codex takes AVIF is untested, so it gets a PNG with the same pixels."""
    picture = Image.new("RGB", (8, 4), (200, 30, 90))
    avif, jpeg = tmp_path / "portrait.avif", tmp_path / "scene.jpg"
    picture.save(avif, "AVIF", quality=100, subsampling="4:4:4")
    jpeg.write_bytes(b"jpeg")
    with Image.open(avif) as decoded:
        expected = decoded.convert("RGB").tobytes()

    def fake_run(
        command: list[str], *, input: bytes, **options: object
    ) -> subprocess.CompletedProcess[bytes]:
        first, second = (Path(item.removeprefix("--image=")) for item in command[-3:-1])
        assert (first.name, second.name) == ("reference-1.png", "reference-2.jpg")
        with Image.open(first) as png:
            assert png.format == "PNG" and png.convert("RGB").tobytes() == expected
        assert second.read_bytes() == b"jpeg"
        events = f'{{"type":"thread.started","thread_id":"{THREAD_ID}"}}\n'
        return subprocess.CompletedProcess(command, 0, events.encode(), b"")

    monkeypatch.setattr(subprocess, "run", fake_run)
    codex.run_codex(Path("codex"), "A portrait.", [avif, jpeg])
    assert avif.exists() and jpeg.exists()


def test_run_codex_reports_why_it_failed(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(command: list[str], **options: object) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(command, 1, b"usage limit reached", b"warning\n")

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(GenerationError, match="usage limit reached"):
        codex.run_codex(Path("codex"), "One.", [])


def test_read_thread_id() -> None:
    events = f'{{"type":"thread.started","thread_id":"{THREAD_ID}"}}\n\n{{"type":"turn.started"}}\n'
    assert codex.read_thread_id(events) == THREAD_ID


def test_read_thread_id_missing() -> None:
    with pytest.raises(GenerationError, match="session ID"):
        codex.read_thread_id('{"type":"turn.started"}\n')


@pytest.mark.parametrize("images", [0, 2])
def test_find_image_needs_exactly_one_and_passes_on_codex_error(
    tmp_path: Path, images: int
) -> None:
    folder = tmp_path / "generated_images" / str(THREAD_ID)
    folder.mkdir(parents=True)
    for number in range(images):
        (folder / f"{number}.png").touch()
    with pytest.raises(GenerationError, match=f"found {images}. Codex said: usage limit reached"):
        codex.find_image(tmp_path, Run(THREAD_ID, "usage limit reached"))


def test_used_prompts_come_from_the_sessions_log(tmp_path: Path) -> None:
    write_session_log(tmp_path, "A portrait.\n</prompt>")
    write_session_log(tmp_path, "Another session.", thread_id=UUID(int=7))
    assert codex.used_prompts(tmp_path, THREAD_ID) == Used(["A portrait.\n</prompt>"])


def test_used_prompts_say_why_they_are_missing(tmp_path: Path) -> None:
    used = codex.used_prompts(tmp_path, THREAD_ID)
    assert used.prompts == [] and "found no log of Codex's session" in used.problem

    write_session_log(tmp_path)
    used = codex.used_prompts(tmp_path, THREAD_ID)
    assert used.prompts == [] and "has no prompt from the image tool" in used.problem


def test_generate_saves_an_exact_copy(prompt_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = prompt_file.parent / "codex-home"
    output = prompt_file.with_name("image.png")
    reference = prompt_file.with_name("earlier.png")
    reference.touch()

    def fake_run(codex: Path, prompt: str, references: list[Path]) -> Run:
        assert (prompt, references) == ("A portrait.", [reference])
        folder = home / "generated_images" / str(THREAD_ID)
        folder.mkdir(parents=True)
        (folder / "exec-1.png").write_bytes(b"image")
        write_session_log(home, "A portrait.")
        return Run(THREAD_ID, "done")

    monkeypatch.setenv("CODEX_HOME", str(home))
    monkeypatch.setattr(codex, "find_codex", lambda: Path("codex"))
    monkeypatch.setattr(codex, "check_login", lambda codex: None)
    monkeypatch.setattr(codex, "run_codex", fake_run)

    made = codex.generate("A portrait.", output, [reference])
    assert made.saved == output
    assert output.read_bytes() == made.original.read_bytes() == b"image"
    assert made.used == Used(["A portrait."])


@pytest.mark.parametrize(("used", "said"), [
    (Used(["A portrait."]), UNCHANGED),
    (Used(["A portrait.\n</prompt>"]), "Warning: the image tool got a different prompt"),
    (Used([], "found no log"), "Warning: the prompt couldn't be checked: found no log"),
])
def test_make_saves_the_image_and_reports_the_prompt_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    used: Used, said: str,
) -> None:
    made = Made(tmp_path / "image.png", tmp_path / "original.png", used)
    monkeypatch.setattr(codex, "generate", lambda prompt, output, references: made)
    assert codex.make("A portrait.", made.saved, []) == 0
    printed = capsys.readouterr().out
    assert printed.startswith(f"Saved: {made.saved}\nOriginal: {made.original}\n")
    assert said in printed


def test_generate_checks_its_files_before_looking_for_codex(
    prompt_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail() -> Path:
        pytest.fail("looked for Codex before checking the files")

    monkeypatch.setattr(codex, "find_codex", fail)
    output = prompt_file.with_name("image.png")
    with pytest.raises(GenerationError, match="isn't a file"):
        codex.generate("A portrait.", output, [prompt_file.with_name("missing.png")])
    output.touch()
    with pytest.raises(GenerationError, match="already exists"):
        codex.generate("A portrait.", output, [])


def test_generate_stops_without_a_chatgpt_login(
    prompt_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(codex: Path) -> None:
        raise GenerationError("Codex isn't signed in with ChatGPT")

    def fail(codex: Path, prompt: str, references: list[Path]) -> Run:
        pytest.fail("ran Codex without a ChatGPT login")

    monkeypatch.setattr(codex, "find_codex", lambda: Path("codex"))
    monkeypatch.setattr(codex, "check_login", refuse)
    monkeypatch.setattr(codex, "run_codex", fail)
    with pytest.raises(GenerationError, match="ChatGPT"):
        codex.generate("A portrait.", prompt_file.with_name("image.png"), [])
