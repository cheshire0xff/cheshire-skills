"""evals.py: what it saves about a run, and the estimate it makes from that. No Claude
session starts here."""

import json
import subprocess
from pathlib import Path
from typing import Any

import evals
import pytest

from helpers import Capture


@pytest.fixture(autouse=True)
def results(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(evals, "RESULTS", tmp_path)
    return tmp_path


def save_run(folder: Path, costs: list[float], without: list[float] | None = None, *,
             model: str = evals.MODEL, error: str | None = None,
             limit: tuple[tuple[float, int], ...] = ()) -> Path:
    """Save a run of one case, as Claude Code does. `costs` holds what each session cost, and
    `without` the same for those without the plugins; a session uses 1,000 tokens per cent, 800
    of them from the cache. `limit` holds the shares of the 5-hour limit that every session saw,
    each with the time it resets."""
    folder.mkdir()
    arms: dict[str, list[dict[str, Any]]] = {"with": [], "without": []}
    for arm, cost in [*(("with", cost) for cost in costs),
                      *(("without", cost) for cost in without or [])]:
        cents = round(cost * 100)
        events: list[dict[str, Any]] = [
            {"type": "system"},
            *({"type": "rate_limit_event", "written_at": f"2026-12-22T16:0{minute}:00.000Z",
               "rate_limit_info": {"unifiedWindows": {
                   "five_hour": {"utilization": share, "resetsAt": reset}}}}
              for minute, (share, reset) in enumerate(limit)),
            {"type": "result", "usage": {
                "input_tokens": 10 * cents, "cache_creation_input_tokens": 100 * cents,
                "cache_read_input_tokens": 800 * cents, "output_tokens": 90 * cents,
                "service_tier": "standard"}}]
        transcript = folder / f"{arm}-{len(arms[arm])}.jsonl"
        transcript.write_text("".join(json.dumps(event) + "\n" for event in events), "utf-8")
        arms[arm].append({"costUsd": cost, "error": error,
                          "tracePath": None if error else str(transcript)})
    file = folder / "aggregate-result.json"
    file.write_text(json.dumps({
        "costUsd": sum([*costs, *(without or [])]), "suite": {"modelOverride": model},
        "cases": [{"name": "small-hint", "arms": arms}]}), "utf-8")
    return file


def rows(text: str) -> dict[str, list[str]]:
    """The estimate's lines by their first word, such as a case's name."""
    return {line.split()[0]: line.split()[1:] for line in text.splitlines()}


def test_an_estimate_goes_by_the_medians_of_earlier_runs(results: Path) -> None:
    evals.add_usage(save_run(results / "1", [0.20, 0.30], without=[0.10]))
    evals.add_usage(save_run(results / "2", [0.90]))
    text = evals.estimate([("small-hint", 3, 3), ("new-case", 1, 0)], evals.MODEL)
    assert rows(text)["small-hint"] == ["6", "$1.20", "120K", "96K"]  # 3 at $0.30, 3 at $0.10
    assert rows(text)["new-case"] == "1 no earlier run with the plugins".split()
    assert rows(text)["total"] == ["7", "$1.20", "120K", "96K"]
    assert "The total leaves out what has no earlier run." in text


def test_only_whole_sessions_with_the_same_model_and_effort_count(
        results: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    save_run(results / "no-usage-saved", [0.90])
    evals.add_usage(save_run(results / "stopped", [0.90], error="timed out after 300s"))
    evals.add_usage(save_run(results / "other-model", [0.90], model="claude-other"))
    with monkeypatch.context() as patch:
        patch.setattr(evals, "EFFORT", "max")
        evals.add_usage(save_run(results / "other-effort", [0.90]))
    text = evals.estimate([("small-hint", 1, 0)], evals.MODEL)
    assert rows(text)["small-hint"] == "1 no earlier run with the plugins".split()


def test_an_estimate_shows_the_share_of_the_plans_limits(results: Path) -> None:
    evals.add_usage(save_run(results / "1", [0.50, 0.50], limit=((0.10, 1000), (0.14, 1000))))
    evals.add_usage(save_run(results / "reset", [0.50, 0.50], limit=((0.99, 1000), (0.01, 2000))))
    text = evals.estimate([("small-hint", 1, 0)], evals.MODEL)
    assert text.endswith("On your plan, that is about 2.0% of the 5-hour limit.")


def test_an_estimate_starts_nothing(monkeypatch: pytest.MonkeyPatch, capsys: Capture) -> None:
    def refuse(*args: object, **options: object) -> None:
        raise AssertionError(f"started {args}")

    monkeypatch.setattr(subprocess, "Popen", refuse)  # subprocess.run uses it too
    assert evals.main(["--full", "--estimate"]) == 0
    assert rows(capsys.readouterr().out)["total"] == ["51"]
