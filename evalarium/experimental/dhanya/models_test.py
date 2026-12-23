from __future__ import annotations

from typing import TYPE_CHECKING

import math

from treekle import PlainTree, from_plain, json_loads

import pytest

from evalarium.experimental.dhanya.models import (
    MessageRecord,
    Score,
    ScoreReason,
    TrialResult,
    TrialStatus,
    Validity,
    append_trial_receipt,
    sha256_resource,
    sha256_text,
)


if TYPE_CHECKING:
    from pathlib import Path


def test_score_rejects_non_finite_passing_value():
    with pytest.raises(ValueError, match="finite"):
        Score(value=math.nan, passed=True, reason=ScoreReason.PASSED)

    infra = Score(value=math.nan, passed=False, reason=ScoreReason.VERIFIER_FAILED)
    assert math.isnan(infra.value)
    assert not infra.passed


def test_trial_result_validation_and_treekle_serialization(tmp_path: Path):
    with pytest.raises(ValueError, match="empty"):
        TrialResult(
            task_name="",
            treatment_name="base",
            attempt=0,
            status=TrialStatus.PASSED,
            validity=Validity.VALID,
            score=Score(value=1.0, passed=True, reason=ScoreReason.PASSED),
            duration_seconds=0.1,
        )

    with pytest.raises(ValueError, match="non-negative"):
        TrialResult(
            task_name="t1",
            treatment_name="base",
            attempt=-1,
            status=TrialStatus.PASSED,
            validity=Validity.VALID,
            score=Score(value=1.0, passed=True, reason=ScoreReason.PASSED),
            duration_seconds=0.1,
        )

    artifact_file = tmp_path / "out.txt"
    result = TrialResult(
        task_name="bugfix_1",
        treatment_name="with_skill",
        attempt=2,
        status=TrialStatus.PASSED,
        validity=Validity.VALID,
        score=Score(value=1.0, passed=True, reason=ScoreReason.PASSED),
        duration_seconds=0.25,
        usage_by_agent={"coder": {"tokens": 42.0}},
        total_usage={"tokens": 42.0},
        messages=(MessageRecord(sender="a", recipient="b", content="done"),),
        skill_digests={"debug": sha256_text("step 1")},
        prompt_digest=sha256_text("fix bug"),
        artifacts={"out.txt": str(artifact_file)},
    )
    assert result.counted is True
    payload = result.as_dict()
    assert payload["schema"] == "evalarium.dhanya.trial_result.v1"
    assert payload["task_name"] == "bugfix_1"

    receipt = tmp_path / "nested" / "receipts.jsonl"
    append_trial_receipt(receipt, result)
    lines = receipt.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    decoded = from_plain(json_loads(lines[0]), dict[str, PlainTree])
    assert decoded["treatment_name"] == "with_skill"


def test_sha256_resource_handles_files_missing_paths_and_strings(tmp_path: Path):
    skill_file = tmp_path / "SKILL.md"
    skill_file.write_text("inspect logs first", encoding="utf-8")
    missing = tmp_path / "missing.md"

    assert sha256_resource(skill_file) == sha256_text("inspect logs first")
    assert sha256_resource(missing) == sha256_text(str(missing))
    assert sha256_resource("inline") == sha256_text("inline")


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
