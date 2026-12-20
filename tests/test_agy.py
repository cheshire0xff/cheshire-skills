"""image-tools agy. agy itself is never run here."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from image_making import agy, cli
from image_making.agy import Run
from image_making.generation import GenerationError, Made
from image_making.prompt_check import UNCHANGED, Used

MAIN = "48c882e4-32e9-4d1b-99aa-24432fa74c7f"
SUBAGENT = "f43a32d3-5f0a-417d-af46-7b3ba6d80e2a"
RUN = Run(MAIN, (SUBAGENT,), agy.SUCCESS, "done")


@pytest.fixture
def prompt_file(tmp_path: Path) -> Path:
    path = tmp_path / "prompt.txt"
    path.write_text("A portrait.\n", encoding="utf-8")
    return path


def events(*, status: str = agy.SUCCESS, response: str = "C:\\image_1.jpg\n") -> str:
    """The events agy prints with --output-format stream-json, as in a real run."""
    lines = [
        {"event": "init", "conversation_id": MAIN,
         "init": {"cwd": "C:\\work", "tools": ["generate_image"],
                  "permission_mode": "request-review"}},
        {"event": "step_update", "step_update": {
            "conversation_id": MAIN, "state": "ACTIVE", "step_type": "subagent",
            "subagent_info": {"subagents": [{"type_name": "image-generator"}]}}},
        {"event": "step_update", "step_update": {
            "conversation_id": MAIN, "state": "DONE", "step_type": "subagent",
            "subagent_info": {"subagents": [{
                "type_name": "image-generator", "conversation_id": SUBAGENT,
                "log_uri": f"file:///C:/brain/{SUBAGENT}/.system_generated/logs/transcript.jsonl"}]}}},
        {"event": "result", "result": {"conversation_id": MAIN, "status": status,
                                       "response": response}},
    ]
    return "\n".join(json.dumps(line) for line in lines) + "\n"


def write_log(home: Path, conversation: str, *prompts: str) -> None:
    """A conversation log as agy writes it, with a call to generate_image for each prompt."""
    log = home / conversation / ".system_generated" / "logs" / "transcript.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    steps = [{"step_index": 0, "source": "SYSTEM", "type": "SYSTEM_MESSAGE",
              "content": "Use generate_image."}]
    steps += [{"step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "tool_calls": [
        {"name": "generate_image", "args": {"AspectRatio": '"3:2"', "ImageName": '"image"',
                                            "Prompt": json.dumps(prompt)}}]}
              for prompt in prompts]
    log.write_text("".join(json.dumps(step) + "\n" for step in steps), encoding="utf-8")


def test_build_request_has_the_exact_prompt() -> None:
    request = agy.build_request("A portrait in {braces}.", [])
    assert request.endswith("<prompt>\nA portrait in {braces}.\n</prompt>\n")
    assert agy.NO_REFERENCES in request
    assert "dangerously" not in request


def test_build_request_lists_the_references_in_order(tmp_path: Path) -> None:
    first, second = tmp_path / "reference-1.png", tmp_path / "reference-2.jpg"
    request = agy.build_request("A portrait.", [first, second])
    assert f"Pass these images as ImagePaths, in this order: {first}, {second}" in request
    assert agy.NO_REFERENCES not in request


def test_check_output_refuses_a_name_used_with_any_image_extension(tmp_path: Path) -> None:
    agy.check_output(tmp_path / "image.png")
    with pytest.raises(GenerationError, match="must end in one of"):
        agy.check_output(tmp_path / "image.txt")
    with pytest.raises(GenerationError, match="isn't a folder"):
        agy.check_output(tmp_path / "missing" / "image.png")
    (tmp_path / "image.jpg").touch()
    with pytest.raises(GenerationError, match=r"image\.jpg already exists"):
        agy.check_output(tmp_path / "image.png")


def test_generate_takes_up_to_three_references(
    prompt_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail() -> Path:
        pytest.fail("looked for agy with too many references")

    monkeypatch.setattr(agy, "find_agy", fail)
    with pytest.raises(GenerationError, match="at most 3"):
        agy.generate("A portrait.", prompt_file.with_name("image.png"), [prompt_file] * 4)


def test_environment_leaves_out_api_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in agy.REMOVED_VARIABLES:
        monkeypatch.setenv(name, "x")
    monkeypatch.setenv("KEPT", "yes")
    environment = agy.environment()
    assert environment["KEPT"] == "yes"
    assert not agy.REMOVED_VARIABLES & environment.keys()


def test_find_agy_takes_it_from_the_path(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: f"/bin/{name}")
    assert agy.find_agy() == Path("/bin/agy")


def test_find_agy_looks_where_its_installer_puts_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: None)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "Local"))
    with pytest.raises(GenerationError, match="agy isn't installed"):
        agy.find_agy()

    installed = (tmp_path / "Local" / "agy" / "bin" / "agy.exe" if os.name == "nt"
                 else tmp_path / ".local" / "bin" / "agy")
    installed.parent.mkdir(parents=True)
    installed.touch()
    assert agy.find_agy() == installed


def test_check_login_says_when_it_is_not_signed_in(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(command: list[str], **options: object) -> subprocess.CompletedProcess[bytes]:
        assert command[1:] == ["login", "--status"]
        return subprocess.CompletedProcess(command, 1, b"Not signed in.\n", b"")

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(GenerationError, match="agy isn't signed in"):
        agy.check_login(Path("agy"))


def test_check_login_says_when_agy_does_not_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(command: list[str], **options: object) -> subprocess.CompletedProcess[bytes]:
        raise subprocess.TimeoutExpired(command, 30)

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(GenerationError, match="too long to say if it's signed in"):
        agy.check_login(Path("agy"))


@pytest.mark.parametrize(("signed_in", "exit_code"), [(True, 0), (False, 1)])
def test_check_makes_no_image(
    monkeypatch: pytest.MonkeyPatch, signed_in: bool, exit_code: int
) -> None:
    def check_login(agy: Path) -> None:
        if not signed_in:
            raise GenerationError("agy isn't signed in")

    def fail(prompt: str, output: Path, references: list[Path]) -> Made:
        pytest.fail("made an image during the check")

    monkeypatch.setattr(agy, "find_agy", lambda: Path("agy"))
    monkeypatch.setattr(agy, "check_login", check_login)
    monkeypatch.setattr(agy, "generate", fail)
    assert cli.main(["agy", "--check"]) == exit_code


@pytest.mark.parametrize("arguments", [[], ["prompt.txt"], ["--output", "image.png"]])
def test_an_image_needs_a_prompt_and_an_output(arguments: list[str]) -> None:
    with pytest.raises(SystemExit) as error:
        cli.main(["agy", *arguments])
    assert error.value.code == 2


def test_agy_command_asks_for_nothing_that_needs_approval() -> None:
    command = agy.agy_command(Path("agy"), "the request")
    assert command[1:3] == ["-p", "the request"]
    assert command[command.index("--output-format") + 1] == "stream-json"
    assert {"--sandbox", "--disable-slash-commands"} <= set(command)
    assert not any("dangerously" in word for word in command)


def test_run_agy_sends_the_exact_prompt_and_hides_file_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    reference = tmp_path / "original-name.png"
    reference.write_bytes(b"image")

    def fake_run(
        command: list[str], *, cwd: Path, **options: object
    ) -> subprocess.CompletedProcess[bytes]:
        request = command[2]
        copy = Path(cwd) / "reference-1.png"
        assert copy.read_bytes() == b"image"
        assert f"in this order: {copy}" in request
        assert "<prompt>\nOne.\n\nTwo.\n</prompt>" in request
        assert "original-name" not in request
        return subprocess.CompletedProcess(command, 0, events().encode(), b"")

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert agy.run_agy(Path("agy"), "One.\n\nTwo.", [reference]) == Run(
        MAIN, (SUBAGENT,), agy.SUCCESS, "C:\\image_1.jpg")


def test_run_agy_reports_why_it_failed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fake_run(command: list[str], **options: object) -> subprocess.CompletedProcess[bytes]:
        output = events(status="ERROR", response="You have used your weekly limit.")
        return subprocess.CompletedProcess(command, 1, output.encode(), b"")

    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(GenerationError) as error:
        agy.run_agy(Path("agy"), "One.", [])
    assert "agy failed (1): ERROR: You have used your weekly limit." in str(error.value)
    assert str(tmp_path / ".gemini" / "antigravity-cli" / "brain" / MAIN) in str(error.value)


def test_run_agy_says_what_agy_printed_when_it_reports_no_conversation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_run(command: list[str], **options: object) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(command, 1, b"", b"Please sign in.\n")

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(GenerationError, match=r"agy failed \(1\): agy didn't report its "
                                              r"conversation ID\. Please sign in\."):
        agy.run_agy(Path("agy"), "One.", [])


def test_read_run_finds_the_conversations_and_how_the_turn_ended() -> None:
    assert agy.read_run("not an event\n" + events()) == Run(
        MAIN, (SUBAGENT,), agy.SUCCESS, "C:\\image_1.jpg")
    with pytest.raises(GenerationError, match="conversation ID"):
        agy.read_run('{"event": "result", "result": {"status": "SUCCESS"}}\n')


def test_find_image_looks_in_the_subagents_folder_too(tmp_path: Path) -> None:
    (tmp_path / MAIN).mkdir()
    (tmp_path / MAIN / "notes.txt").touch()
    (tmp_path / SUBAGENT).mkdir()
    (tmp_path / SUBAGENT / "image_1.jpg").touch()
    assert agy.find_image(tmp_path, RUN) == tmp_path / SUBAGENT / "image_1.jpg"


@pytest.mark.parametrize("images", [0, 2])
def test_find_image_needs_exactly_one_and_passes_on_what_agy_said(
    tmp_path: Path, images: int
) -> None:
    (tmp_path / MAIN).mkdir()
    for number in range(images):
        (tmp_path / MAIN / f"image_{number}.jpg").touch()
    with pytest.raises(GenerationError, match=f"found {images}. agy said: done"):
        agy.find_image(tmp_path, RUN)


def test_used_prompts_come_from_every_conversations_log(tmp_path: Path) -> None:
    write_log(tmp_path, MAIN)
    write_log(tmp_path, SUBAGENT, 'A "quoted" portrait.\n</prompt>')
    assert agy.used_prompts(tmp_path, RUN) == Used(['A "quoted" portrait.\n</prompt>'])


def test_used_prompts_say_why_they_are_missing(tmp_path: Path) -> None:
    used = agy.used_prompts(tmp_path, RUN)
    assert used.prompts == [] and f"found no conversation log in {tmp_path / MAIN}" in used.problem

    write_log(tmp_path, MAIN)
    used = agy.used_prompts(tmp_path, RUN)
    assert used.prompts == [] and "have no call to generate_image" in used.problem


def test_generate_saves_an_exact_copy_with_the_images_extension(
    prompt_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = prompt_file.parent / "home"
    brain = home / ".gemini" / "antigravity-cli" / "brain"
    output = prompt_file.with_name("image.png")
    reference = prompt_file.with_name("earlier.png")
    reference.touch()

    def fake_run(agy: Path, prompt: str, references: list[Path]) -> Run:
        assert (prompt, references) == ("A portrait.", [reference])
        write_log(brain, SUBAGENT, "A portrait.")
        (brain / MAIN).mkdir(parents=True)
        (brain / MAIN / "image_1797732617810.jpg").write_bytes(b"jpeg")
        return RUN

    monkeypatch.setattr(Path, "home", lambda: home)
    monkeypatch.setattr(agy, "find_agy", lambda: Path("agy"))
    monkeypatch.setattr(agy, "check_login", lambda agy: None)
    monkeypatch.setattr(agy, "run_agy", fake_run)

    made = agy.generate("A portrait.", output, [reference])
    assert made.saved == prompt_file.with_name("image.jpg")
    assert made.saved.read_bytes() == made.original.read_bytes() == b"jpeg"
    assert made.used == Used(["A portrait."])
    assert not output.exists()


def test_generate_checks_its_files_before_looking_for_agy(
    prompt_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail() -> Path:
        pytest.fail("looked for agy before checking the files")

    monkeypatch.setattr(agy, "find_agy", fail)
    output = prompt_file.with_name("image.png")
    with pytest.raises(GenerationError, match="isn't a file"):
        agy.generate("A portrait.", output, [prompt_file.with_name("missing.png")])
    output.with_suffix(".jpg").touch()
    with pytest.raises(GenerationError, match="already exists"):
        agy.generate("A portrait.", output, [])


def test_make_reports_the_image_and_the_prompt_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    made = Made(tmp_path / "image.jpg", tmp_path / "image_1.jpg", Used(["A portrait."]))
    monkeypatch.setattr(agy, "generate", lambda prompt, output, references: made)
    assert agy.make("A portrait.", tmp_path / "image.png", []) == 0
    assert capsys.readouterr().out == (
        f"Saved: {made.saved}\nOriginal: {made.original}\n{UNCHANGED}\n")


def test_make_says_when_nothing_was_saved(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fail(prompt: str, output: Path, references: list[Path]) -> Made:
        raise GenerationError("agy isn't signed in")

    monkeypatch.setattr(agy, "generate", fail)
    assert agy.make("A portrait.", Path("image.png"), []) == 1
    assert capsys.readouterr().err == "No image saved: agy isn't signed in\n"
