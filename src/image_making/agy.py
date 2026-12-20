"""image-tools agy: make one image from a prompt with Antigravity's built-in image tool.

It runs the Antigravity CLI (agy) once, headless, in an empty folder, and tells it to pass
the prompt word for word to its image tool, generate_image, which agy usually leaves to
its image-generator subagent. It saves an exact copy of the image, with the image's own
extension. Then it checks in agy's conversation logs that the image tool got the prompt
unchanged; a difference is only a warning.

Uses the Antigravity limits of the Google account agy is signed in with, and its AI
credits only if the user turned on AI credit overages. It never uses an API key and never
retries.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError

from image_making import IMAGE_SUFFIXES
from image_making.generation import (
    GenerationError,
    Made,
    check_references,
    environment_without,
    read_prompt,
    save_copy,
    taken,
)
from image_making.prompt_check import Used, report
from image_making.references import numbered_copies

# API keys, and other ways for agy to work through someone other than its signed-in
# account, which might charge for it.
REMOVED_VARIABLES = frozenset({
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "GOOGLE_APPLICATION_CREDENTIALS",
    "GOOGLE_GEMINI_BASE_URL",
    "AGY_ADC_AUTH",
})
LOGIN_TIMEOUT_SECONDS = 30
IMAGE_TIMEOUT_SECONDS = 540
PRINT_TIMEOUT = "480s"  # agy ends the turn itself, before the command is stopped
MAX_REFERENCES = 3  # the most that generate_image takes
IMAGE_TOOL = "generate_image"
SUCCESS = "SUCCESS"  # the status of a turn that finished

INSTRUCTIONS = """\
Generate exactly one image with the built-in generate_image tool, yourself or through \
the image-generator subagent.

Rules:
- The text between <prompt> and </prompt> must reach generate_image's Prompt argument \
verbatim. Do not add to, shorten, restructure or reword it.
- If you give the work to the image-generator subagent, give it this whole message \
unchanged, so that it follows these rules too.
- Set AspectRatio to the one that best matches the format the prompt asks for, or leave \
it out if the prompt doesn't say. Set ImageName to "image".
- Call generate_image once only. If it fails or hits a limit, stop and report the exact \
error. Do not retry.
- Do not run shell commands, search the web, or create, copy, move or edit any files. \
Leave the image where generate_image saves it.
- When it is done, reply only with the saved image's path."""
NO_REFERENCES = "- There are no input images. Pass no ImagePaths."
REFERENCES = "- Pass these images as ImagePaths, in this order: {paths}"


@dataclass(frozen=True)
class Run:
    conversation_id: str  # names the folder agy saves the image in
    subagent_ids: tuple[str, ...]  # the conversations of the subagents it started
    status: str  # SUCCESS, or how the turn ended otherwise
    reply: str


# What image-tools agy reads of the events `agy --output-format stream-json` prints.

class _Subagent(BaseModel):
    conversation_id: str | None = None


class _SubagentInfo(BaseModel):
    subagents: list[_Subagent] = Field(default_factory=list)


class _StepUpdate(BaseModel):
    subagent_info: _SubagentInfo | None = None


class _Result(BaseModel):
    status: str = ""
    response: str = ""


class _Event(BaseModel):
    event: str = ""
    conversation_id: str | None = None
    step_update: _StepUpdate | None = None
    result: _Result | None = None


# What the prompt check reads of a conversation log's steps.

class _ToolCall(BaseModel):
    name: str = ""
    args: dict[str, object] = Field(default_factory=dict)


class _Step(BaseModel):
    tool_calls: list[_ToolCall] = Field(default_factory=list)


def build_request(prompt: str, references: list[Path]) -> str:
    """Put the prompt into the instructions for agy, with the reference pictures' paths."""
    inputs = (REFERENCES.format(paths=", ".join(str(path) for path in references))
              if references else NO_REFERENCES)
    return f"{INSTRUCTIONS}\n{inputs}\n\n<prompt>\n{prompt}\n</prompt>\n"


def check_output(output: Path) -> None:
    if output.suffix.lower() not in IMAGE_SUFFIXES:
        raise GenerationError(
            f"the output file must end in one of {', '.join(sorted(IMAGE_SUFFIXES))}")
    if (existing := taken(output)) is not None:
        raise GenerationError(f"{existing} already exists")
    if not output.parent.is_dir():
        raise GenerationError(f"{output.parent} isn't a folder")


def find_agy() -> Path:
    """Return agy from PATH, or from where its installer puts it."""
    on_path = shutil.which("agy")
    if on_path is not None:
        return Path(on_path)
    if os.name == "nt":
        local = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        installed = local / "agy" / "bin" / "agy.exe"
    else:
        installed = Path.home() / ".local" / "bin" / "agy"
    if not installed.is_file():
        raise GenerationError("agy isn't installed")
    return installed


def environment() -> dict[str, str]:
    """Return the environment without the API keys and accounts agy could charge to."""
    return environment_without(REMOVED_VARIABLES)


def conversations() -> Path:
    """Where agy keeps each conversation's files, its images and logs included, in a folder
    named after the conversation's ID."""
    return Path.home() / ".gemini" / "antigravity-cli" / "brain"


def check_login(agy: Path) -> None:
    try:
        # Captured, so that the account's address isn't printed.
        result = subprocess.run(
            [str(agy), "login", "--status"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            env=environment(),
            timeout=LOGIN_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise GenerationError("agy took too long to say if it's signed in") from error
    if result.returncode != 0:
        raise GenerationError("agy isn't signed in")


def agy_command(agy: Path, request: str) -> list[str]:
    # Without --dangerously-skip-permissions, agy refuses whatever would need the user's
    # approval, and --sandbox restricts its terminal too.
    return [
        str(agy),
        "-p",
        request,
        "--output-format",
        "stream-json",
        "--disable-slash-commands",
        "--sandbox",
        "--print-timeout",
        PRINT_TIMEOUT,
    ]


def read_run(events: str) -> Run:
    """What the events say about the run: its conversation, its subagents' conversations,
    and how the turn ended."""
    conversation: str | None = None
    subagents: list[str] = []
    status = reply = ""
    for line in events.splitlines():
        try:
            event = _Event.model_validate_json(line)
        except ValidationError:  # not an event, such as a blank line
            continue
        if event.event == "init" and event.conversation_id:
            conversation = event.conversation_id
        info = event.step_update.subagent_info if event.step_update else None
        for subagent in info.subagents if info else []:
            if subagent.conversation_id and subagent.conversation_id not in subagents:
                subagents.append(subagent.conversation_id)
        if event.result is not None:
            status, reply = event.result.status, event.result.response
    if conversation is None:
        raise GenerationError("agy didn't report its conversation ID")
    return Run(conversation, tuple(subagents), status, reply.strip())


def run_agy(agy: Path, prompt: str, references: list[Path]) -> Run:
    """Run agy once, in an empty folder except for copies of the reference images.

    The copies keep the original file names and folders out of the request. An AVIF
    reference is copied as a PNG, since whether generate_image takes AVIF is untested.
    """
    with tempfile.TemporaryDirectory(prefix="agy-", ignore_cleanup_errors=True) as name:
        folder = Path(name)
        copies = numbered_copies(references, folder)
        result = subprocess.run(
            agy_command(agy, build_request(prompt, copies)),
            cwd=folder,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            env=environment(),
            timeout=IMAGE_TIMEOUT_SECONDS,
            check=False,
        )
    stderr = result.stderr.decode(errors="replace").strip()
    try:
        run = read_run(result.stdout.decode(errors="replace"))
    except GenerationError as error:
        raise GenerationError(
            f"agy failed ({result.returncode}): {error}. {stderr[-1000:]}".strip()) from None
    if result.returncode != 0 or run.status != SUCCESS:
        said = "\n".join(part for part in (stderr, f"{run.status}: {run.reply}") if part)
        raise GenerationError(
            f"agy failed ({result.returncode}): {said[-1000:]}\nIt may still have made an "
            f"image, in {conversations() / run.conversation_id}")
    return run


def _folders(home: Path, run: Run) -> list[Path]:
    """The run's conversation folders: its own, then its subagents'."""
    return [home / conversation for conversation in (run.conversation_id, *run.subagent_ids)]


def find_image(home: Path, run: Run) -> Path:
    images = [path for folder in _folders(home, run) if folder.is_dir()
              for path in sorted(folder.iterdir())
              if path.suffix.lower() in IMAGE_SUFFIXES and path.is_file()]
    if len(images) != 1:
        raise GenerationError(
            f"expected one image in {home / run.conversation_id} or its subagents' folders, "
            f"found {len(images)}. agy said: {run.reply or 'nothing'}"
        )
    return images[0]


def used_prompts(home: Path, run: Run) -> Used:
    """The prompts generate_image got, from the logs of the run's conversations, which agy
    writes as .system_generated/logs/transcript.jsonl in each conversation's folder."""
    logs = [folder / ".system_generated" / "logs" / "transcript.jsonl"
            for folder in _folders(home, run)]
    found = [log for log in logs if log.is_file()]
    if not found:
        return Used([], f"found no conversation log in {logs[0].parents[2]}")
    prompts: list[str] = []
    try:
        for log in found:
            with log.open(encoding="utf-8", errors="replace") as lines:
                for line in lines:
                    prompts += _image_prompts(line)
    except OSError as error:
        return Used([], f"agy's conversation log can't be read: {error}")
    if not prompts:
        return Used([], f"agy's conversation logs have no call to {IMAGE_TOOL}: "
                        f"{', '.join(str(log) for log in found)}")
    return Used(prompts)


def _image_prompts(line: str) -> list[str]:
    """The prompts of the calls to generate_image in a line of a conversation log."""
    if IMAGE_TOOL not in line:
        return []
    try:
        step = _Step.model_validate_json(line)
    except ValidationError:
        return []
    return [prompt for call in step.tool_calls if call.name == IMAGE_TOOL
            and (prompt := _argument(call.args.get("Prompt"))) is not None]


def _argument(value: object) -> str | None:
    """A text argument of a tool call, which agy's log keeps as JSON."""
    if not isinstance(value, str):
        return None
    try:
        decoded = json.loads(value)
    except ValueError:
        return value
    return decoded if isinstance(decoded, str) else value


def generate(prompt: str, output: Path, references: list[Path]) -> Made:
    """Make the image, save a copy with the image's extension, and say what agy made and
    which prompts its image tool used."""
    # Find every problem we can before using any of the account's limits.
    check_output(output)
    check_references(references, MAX_REFERENCES)
    agy = find_agy()
    check_login(agy)

    run = run_agy(agy, prompt, references)
    home = conversations()
    original = find_image(home, run)
    saved = output.with_suffix(original.suffix.lower())
    save_copy(original, saved)
    return Made(saved, original, used_prompts(home, run))


def make(prompt: str, output: Path, references: list[Path]) -> int:
    """Make the image, print what happened, and return the exit status."""
    try:
        made = generate(prompt, output, references)
    except subprocess.TimeoutExpired:
        print(
            "agy took too long. It may still have made an image, so check the newest "
            f"folders in {conversations()} before trying again.",
            file=sys.stderr,
        )
        return 1
    except (GenerationError, OSError, ValueError) as error:
        print(f"No image saved: {error}", file=sys.stderr)
        return 1
    print(f"Saved: {made.saved}\nOriginal: {made.original}\n{report(prompt, made.used)}")
    return 0


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "prompt_file", nargs="?", type=Path, help="a UTF-8 text file that holds only the prompt"
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="the new file to save the image to; its extension changes to match the image, "
        "usually .jpg",
    )
    parser.add_argument(
        "--reference",
        type=Path,
        action="append",
        default=[],
        help="an image to send with the prompt, which must say how to use it; "
        f"repeat for more (up to {MAX_REFERENCES}), in the order the prompt mentions them",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="only check that agy is installed and signed in; makes no image",
    )


def run_command(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    prompt_file: Path | None = args.prompt_file
    output: Path | None = args.output
    try:
        if args.check:
            check_login(find_agy())
            print("agy is installed and signed in")
            return 0
        if prompt_file is None or output is None:
            parser.error("a prompt file and --output are needed to make an image")
        prompt = read_prompt(prompt_file)
    except (GenerationError, OSError, ValueError) as error:
        print(f"No image saved: {error}", file=sys.stderr)
        return 1
    return make(prompt, output, args.reference)
