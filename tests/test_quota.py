"""image-tools quota. Neither Codex nor agy is run here."""

import io
import json
import subprocess
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest

from image_making import agy, cli, quota
from image_making.generation import GenerationError
from image_making.quota import Limit, Report, Tool

RESETS = 1799797646  # Unix time
CODEX_ANSWER = {"id": 2, "result": {
    "ordinaryUsageAllowed": True,
    "rateLimits": {"limitId": "codex", "limitName": None,
                   "primary": {"usedPercent": 19, "windowDurationMins": 43200,
                               "resetsAt": RESETS},
                   "secondary": None, "planType": "go"},
    "rateLimitsByLimitId": None,
}}
AGY_USAGE = {"conversation_id": "", "status": "SUCCESS", "response": "Gemini Models ...",
             "command": {"name": "usage", "data": {"groups": [{
                 "name": "Gemini Models",
                 "description": "Models within this group: Gemini Helium, Gemini Hydrogen",
                 "buckets": [{"id": "gemini-weekly", "name": "Weekly Limit Remaining",
                              "window": "weekly", "remaining_fraction": 0.8905,
                              "reset_time": "2026-12-27T01:42:40Z"}]}]}}}
CODEX_LIMIT = Limit(name="codex", window="30 days", remaining_percent=81.0,
                    resets_at=datetime.fromtimestamp(RESETS, UTC))


def lines(*messages: object) -> list[bytes]:
    return [json.dumps(message).encode() + b"\n" for message in messages]


@pytest.mark.parametrize(("minutes", "words"), [
    (43200, "30 days"), (10080, "7 days"), (1440, "1 day"), (300, "5 hours"), (90, "90 minutes"),
    (0, None), (None, None),
])
def test_duration(minutes: int | None, words: str | None) -> None:
    assert quota.duration(minutes) == words


def test_codex_answer_gives_the_limits_left() -> None:
    answer = quota.read_codex_answer([
        *lines({"id": 1, "result": {"userAgent": "image-tools/1"}},
               {"method": "skills/changed", "params": {}}),
        b"\n",
        *lines(CODEX_ANSWER),
    ])
    assert quota.codex_limits(answer) == [CODEX_LIMIT]


def test_codex_limits_cover_every_bucket_and_window() -> None:
    window = {"usedPercent": 40, "windowDurationMins": 300, "resetsAt": None}
    answer = quota.read_codex_answer(lines({"id": 2, "result": {
        "rateLimits": {"limitId": "codex"},
        "rateLimitsByLimitId": {
            "codex": {"limitId": "codex", "primary": window,
                      "secondary": {"usedPercent": 110, "windowDurationMins": 10080}},
            "other": {"limitId": "other", "limitName": "Other model", "primary": window},
        },
    }}))
    assert [(limit.name, limit.window, limit.remaining_percent, limit.resets_at)
            for limit in quota.codex_limits(answer)] == [
        ("codex", "5 hours", 60.0, None), ("codex", "7 days", 0.0, None),
        ("Other model", "5 hours", 60.0, None)]


@pytest.mark.parametrize(("answers", "said"), [
    (lines({"id": 2, "error": {"message": "not signed in"}}),
     "Codex couldn't read its limits: not signed in"),
    (lines({"id": 1, "result": {}}), "Codex stopped without saying its limits"),
    (lines({"id": 2, "result": {"rateLimits": "?"}}), "in a form this doesn't know"),
])
def test_codex_answer_says_why_there_are_no_limits(answers: list[bytes], said: str) -> None:
    with pytest.raises(GenerationError, match=said):
        quota.read_codex_answer(answers)


class FakeAppServer:
    """Codex's app server, which answers only while its input stays open."""

    def __init__(self) -> None:
        self.stdin = io.BytesIO()
        self.stdout = self._answers()
        self.stopped = False

    def _answers(self) -> Iterator[bytes]:
        assert b"account/rateLimits/read" in self.stdin.getvalue()
        yield from lines({"id": 1, "result": {}})
        if not self.stdin.closed:
            yield from lines(CODEX_ANSWER)

    def wait(self, timeout: float | None = None) -> int:
        self.stopped = True
        return 0

    def kill(self) -> None:
        self.stopped = True


def test_ask_codex_keeps_asking_until_it_answers(monkeypatch: pytest.MonkeyPatch) -> None:
    server = FakeAppServer()

    def fake_popen(command: list[str], **options: object) -> FakeAppServer:
        assert command[1:] == ["app-server"]
        return server

    monkeypatch.setattr(subprocess, "Popen", fake_popen)
    assert quota.codex_limits(quota.ask_codex(Path("codex"))) == [CODEX_LIMIT]
    assert server.stopped and server.stdin.closed


def test_ask_agy_gives_the_limits_left(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(command: list[str], **options: object) -> subprocess.CompletedProcess[bytes]:
        assert command[1:] == ["usage", "--json"]
        output = "An update is available.\n" + json.dumps(AGY_USAGE) + "\n"
        return subprocess.CompletedProcess(command, 0, output.encode(), b"")

    monkeypatch.setattr(subprocess, "run", fake_run)
    [limit] = quota.agy_limits(quota.ask_agy(Path("agy")))
    assert (limit.name, limit.window, limit.resets_at) == (
        "Gemini Models", "weekly", datetime(2026, 12, 27, 1, 42, 40, tzinfo=UTC))
    assert limit.remaining_percent == pytest.approx(89.05)


def test_ask_agy_says_why_there_are_no_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(command: list[str], **options: object) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(command, 1, b"", b"Not signed in.\n")

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(GenerationError, match=r"couldn't read its limits \(1\): Not signed in"):
        quota.ask_agy(Path("agy"))


def test_ask_reports_a_tool_that_isnt_installed(monkeypatch: pytest.MonkeyPatch) -> None:
    def not_installed() -> Path:
        raise GenerationError("agy isn't installed")

    monkeypatch.setattr(agy, "find_agy", not_installed)
    assert quota.ask(Tool.AGY) == Report(tool=Tool.AGY, error="agy isn't installed")


def test_table_shows_every_limit_the_same_way() -> None:
    agy_limit = Limit(name="Gemini Models", window="weekly", remaining_percent=89.05,
                      resets_at=None)
    table = quota.table([
        Report(tool=Tool.CODEX, limits=[CODEX_LIMIT]),
        Report(tool=Tool.AGY, limits=[agy_limit]),
        Report(tool=Tool.AGY, error="agy isn't signed in"),
    ]).splitlines()
    assert CODEX_LIMIT.resets_at is not None
    resets = CODEX_LIMIT.resets_at.astimezone().strftime("%Y-%m-%d %H:%M %z")
    assert table == [
        "tool   limit          window   left  resets",
        f"codex  codex          30 days  81%   {resets}",
        "agy    Gemini Models  weekly   89%   -",
        "agy: no limits shown: agy isn't signed in",
    ]


@pytest.mark.parametrize(("arguments", "asked", "exit_code"), [
    ([], [Tool.CODEX, Tool.AGY], 1),
    (["--tool", "codex", "--tool", "codex"], [Tool.CODEX], 0),
])
def test_cli_asks_each_tool_once_and_prints_json(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    arguments: list[str], asked: list[Tool], exit_code: int,
) -> None:
    def fake_ask(tool: Tool) -> Report:
        if tool == Tool.AGY:
            return Report(tool=tool, error="agy isn't installed")
        return Report(tool=tool, limits=[CODEX_LIMIT])

    monkeypatch.setattr(quota, "ask", fake_ask)
    assert cli.main(["quota", "--json", *arguments]) == exit_code
    reports = json.loads(capsys.readouterr().out)
    assert [report["tool"] for report in reports] == asked
    assert reports[0]["limits"] == [{"name": "codex", "window": "30 days",
                                     "remaining_percent": 81.0,
                                     "resets_at": "2027-01-12T23:47:26Z"}]
