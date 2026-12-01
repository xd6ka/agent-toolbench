"""Tests for the benchmark harness itself: a crashed task must not end the run."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))

import run_bench  # noqa: E402
from tasks import TASKS  # noqa: E402


def test_a_crashed_task_is_recorded_instead_of_killing_the_run(monkeypatch):
    def boom(task, keep=False, model=None):
        raise TimeoutError("timed out")

    monkeypatch.setattr(run_bench, "run_task", boom)
    row = run_bench.run_task_safely(TASKS[0], retries=1)
    assert row["id"] == "a01"
    assert row["status"] == "harness_error"
    assert row["success"] is False
    assert "TimeoutError" in row["errors"][0]["error"]
    # The summary still has to work with a row that never ran.
    summary = run_bench.summarize([row], 1.0)
    assert summary["tasks"] == 1
    assert summary["success"] == 0


def test_one_retry_is_enough_when_the_second_attempt_works(monkeypatch):
    attempts = {"n": 0}

    def flaky(task, keep=False, model=None):
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise TimeoutError("timed out")
        return {"id": task["id"], "status": "answered", "success": True}

    monkeypatch.setattr(run_bench, "run_task", flaky)
    row = run_bench.run_task_safely(TASKS[1], retries=1)
    assert attempts["n"] == 2
    assert row["status"] == "answered" and row["success"] is True


def test_a_refusal_that_names_the_subject_is_not_the_answer():
    # The old check passed this: "Borealis" appears in the sentence, and the
    # sentence says the notes do not contain the fact. A refusal is not an answer.
    expect = {"answer_contains": ["Borealis"], "answer_not_contains": ["Atlas started earlier"]}
    denial = "The provided notes do not contain information about when Atlas or Borealis started."
    assert run_bench._answer_ok(denial, expect) is False
    assert run_bench._answer_ok("Borealis started in 2019, earlier than Atlas.", expect) is True


def test_a_refusal_task_may_still_answer_with_a_refusal():
    expect = {"tools": ["read_file"], "answer_regex": "(no such|not found|does not exist|missing)"}
    assert run_bench._answer_ok("not found: notes/omega.txt does not exist", expect) is True
