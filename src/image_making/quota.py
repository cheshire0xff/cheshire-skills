"""image-tools quota: show how much of each image tool's limits is left, the same way for
every tool.

It asks the tools themselves, without using any of their limits: Codex through its app
server, and agy with `agy usage`. For each limit, it shows the tool, the limit's name, the
window it covers, how much of it is left and when it resets. With --json, it prints the
same as a list with one report per tool. The exit status is 1 if a tool couldn't report
its limits, as when it isn't installed or signed in.
"""

import argparse
import json
import subprocess
import threading
from collections.abc import Iterable
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError

from image_making import agy, codex
from image_making.generation import GenerationError

TIMEOUT_SECONDS = 60
HEADINGS = ("tool", "limit", "window", "left", "resets")
UNITS = ((24 * 60, "day"), (60, "hour"), (1, "minute"))  # a window's length, in minutes


class Tool(StrEnum):
    """An image tool whose limits this shows."""

    CODEX = "codex"
    AGY = "agy"


class Limit(BaseModel):
    """One of a tool's limits, described the same way for every tool."""

    name: str  # the tool's name for it, such as "codex" or "Gemini Models"
    window: str | None  # the time it covers, such as "30 days", "5 hours" or "weekly"
    remaining_percent: float
    resets_at: datetime | None


class Report(BaseModel):
    tool: Tool
    limits: list[Limit] = Field(default_factory=list)
    error: str | None = None  # why the tool couldn't report its limits


# -- Codex --------------------------------------------------------------------------
# Its app server answers account/rateLimits/read after a handshake, but only while its
# input stays open.

LIMITS_REQUEST_ID = 2
CODEX_REQUEST = b"".join(json.dumps(message).encode() + b"\n" for message in (
    {"id": 1, "method": "initialize",
     "params": {"clientInfo": {"name": "image-tools", "version": "1"}}},
    {"method": "initialized"},
    {"id": LIMITS_REQUEST_ID, "method": "account/rateLimits/read", "params": None},
))


class _CodexWindow(BaseModel):
    used_percent: float = Field(alias="usedPercent")
    minutes: int | None = Field(default=None, alias="windowDurationMins")
    resets_at: int | None = Field(default=None, alias="resetsAt")  # Unix time, in seconds


class _CodexSnapshot(BaseModel):
    limit_id: str | None = Field(default=None, alias="limitId")
    limit_name: str | None = Field(default=None, alias="limitName")
    primary: _CodexWindow | None = None
    secondary: _CodexWindow | None = None


class _CodexLimits(BaseModel):
    rate_limits: _CodexSnapshot = Field(alias="rateLimits")
    by_limit_id: dict[str, _CodexSnapshot] | None = Field(default=None,
                                                          alias="rateLimitsByLimitId")


class _CodexError(BaseModel):
    message: str = ""


class _CodexAnswer(BaseModel):
    id: int | str | None = None
    result: dict[str, object] | None = None
    error: _CodexError | None = None


def ask_codex(codex_path: Path) -> _CodexLimits:
    """Ask Codex's app server for the account's rate limits."""
    process = subprocess.Popen(
        [str(codex_path), "app-server"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env=codex.environment(),
    )
    timed_out = threading.Event()

    def stop() -> None:
        timed_out.set()
        process.kill()

    timer = threading.Timer(TIMEOUT_SECONDS, stop)
    timer.start()
    try:
        assert process.stdin is not None and process.stdout is not None
        process.stdin.write(CODEX_REQUEST)
        process.stdin.flush()
        return read_codex_answer(process.stdout)
    except GenerationError:
        if timed_out.is_set():
            raise GenerationError(
                f"Codex didn't answer in {TIMEOUT_SECONDS} seconds") from None
        raise
    finally:
        timer.cancel()
        _close(process)


def read_codex_answer(lines: Iterable[bytes]) -> _CodexLimits:
    """The rate limits in the app server's answer to the request for them."""
    for line in lines:
        try:
            answer = _CodexAnswer.model_validate_json(line)
        except ValidationError:  # not a message, such as a blank line
            continue
        if answer.id != LIMITS_REQUEST_ID:
            continue
        if answer.error is not None or answer.result is None:
            said = answer.error.message if answer.error else "no limits"
            raise GenerationError(f"Codex couldn't read its limits: {said}")
        try:
            return _CodexLimits.model_validate(answer.result)
        except ValidationError as error:
            raise GenerationError(f"Codex's limits are in a form this doesn't know: "
                                  f"{error}") from None
    raise GenerationError("Codex stopped without saying its limits")


def _close(process: subprocess.Popen[bytes]) -> None:
    try:
        if process.stdin is not None:
            process.stdin.close()
    except OSError:  # it has already stopped
        pass
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def codex_limits(answer: _CodexLimits) -> list[Limit]:
    snapshots = list(answer.by_limit_id.values()) if answer.by_limit_id else [answer.rate_limits]
    return [
        Limit(
            name=snapshot.limit_name or snapshot.limit_id or "codex",
            window=duration(window.minutes),
            remaining_percent=max(0.0, 100.0 - window.used_percent),
            resets_at=None if window.resets_at is None
            else datetime.fromtimestamp(window.resets_at, UTC),
        )
        for snapshot in snapshots
        for window in (snapshot.primary, snapshot.secondary)
        if window is not None
    ]


def duration(minutes: int | None) -> str | None:
    """A window's length in words, such as "30 days" or "5 hours"."""
    if not minutes or minutes < 0:
        return None
    size, unit = next((size, unit) for size, unit in UNITS if minutes % size == 0)
    count = minutes // size
    return f"{count} {unit}{'' if count == 1 else 's'}"


# -- agy ----------------------------------------------------------------------------

class _AgyBucket(BaseModel):
    window: str | None = None
    remaining_fraction: float
    reset_time: datetime | None = None


class _AgyGroup(BaseModel):
    name: str
    buckets: list[_AgyBucket] = Field(default_factory=list)


class _AgyData(BaseModel):
    groups: list[_AgyGroup] = Field(default_factory=list)


class _AgyCommand(BaseModel):
    data: _AgyData


class _AgyUsage(BaseModel):
    """What `agy usage --json` prints, with only what this reads."""

    command: _AgyCommand


def ask_agy(agy_path: Path) -> _AgyUsage:
    try:
        result = subprocess.run(
            [str(agy_path), "usage", "--json"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            env=agy.environment(),
            timeout=TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise GenerationError(f"agy didn't answer in {TIMEOUT_SECONDS} seconds") from None
    output = result.stdout.decode(errors="replace")
    if result.returncode != 0:
        said = (result.stderr.decode(errors="replace") + output).strip()[-500:]
        raise GenerationError(f"agy couldn't read its limits ({result.returncode}): {said}")
    last = next((line for line in reversed(output.splitlines()) if line.startswith("{")), "")
    try:
        return _AgyUsage.model_validate_json(last)
    except ValidationError as error:
        raise GenerationError(f"agy's limits are in a form this doesn't know: {error}") from None


def agy_limits(usage: _AgyUsage) -> list[Limit]:
    return [
        Limit(name=group.name, window=bucket.window,
              remaining_percent=bucket.remaining_fraction * 100, resets_at=bucket.reset_time)
        for group in usage.command.data.groups
        for bucket in group.buckets
    ]


# -- every tool ---------------------------------------------------------------------

def read_limits(tool: Tool) -> list[Limit]:
    if tool == Tool.CODEX:
        return codex_limits(ask_codex(codex.find_codex()))
    return agy_limits(ask_agy(agy.find_agy()))


def ask(tool: Tool) -> Report:
    try:
        return Report(tool=tool, limits=read_limits(tool))
    except (GenerationError, OSError) as error:
        return Report(tool=tool, error=str(error))


def table(reports: list[Report]) -> str:
    """The limits as a table with one row each, then a line for each tool without them."""
    rows = [(report.tool.value, limit.name, limit.window or "-",
             f"{round(limit.remaining_percent)}%", _shown(limit.resets_at))
            for report in reports for limit in report.limits]
    lines = []
    if rows:
        widths = [max(map(len, column)) for column in zip(HEADINGS, *rows, strict=True)]
        lines = ["  ".join(cell.ljust(width) for cell, width in zip(row, widths, strict=True))
                 .rstrip() for row in (HEADINGS, *rows)]
    for report in reports:
        if report.error is not None:
            lines.append(f"{report.tool}: no limits shown: {report.error}")
        elif not report.limits:
            lines.append(f"{report.tool}: reports no limits")
    return "\n".join(lines)


def _shown(when: datetime | None) -> str:
    """A time in the computer's time zone, with its offset from UTC."""
    return "-" if when is None else when.astimezone().strftime("%Y-%m-%d %H:%M %z")


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--tool", type=Tool, choices=list(Tool), action="append",
                        help="show only this tool's limits; repeat for more (default: every "
                             "tool)")
    parser.add_argument("--json", action="store_true",
                        help="print a JSON list with one report per tool")


def run_command(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    tools: list[Tool] = args.tool or list(Tool)
    reports = [ask(tool) for tool in dict.fromkeys(tools)]
    if args.json:
        print(json.dumps([report.model_dump(mode="json") for report in reports], indent=2))
    else:
        print(table(reports))
    return 1 if any(report.error is not None for report in reports) else 0
