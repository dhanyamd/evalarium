from pathlib import Path

import pytest

from evalarium.experimental.gabriel.evals.core.evidence.runs import (
    EvaluationExecution,
    EvaluationRun,
    aggregate_status,
)


def _run(status: str) -> EvaluationExecution:
    return EvaluationExecution(
        evaluation_run_id="eval-run",
        run_id=f"run-{status}",
        evaluation="baseline",
        repetition=1,
        status=status,
        receipt_ref="receipt.json",
    )


def test_run_records_round_trip_and_write(tmp_path: Path) -> None:
    record = EvaluationRun(
        evaluation="comparison",
        run_id="run",
        status="complete",
        executions=(_run("complete"),),
        config_sha256="abc",
    )
    payload = record.as_dict()
    assert payload["schema"] == "rekursiv.evaluation_run.v1"
    assert EvaluationRun.from_dict(payload).run_id == "run"
    assert record.write(tmp_path / "run.json").is_file()


@pytest.mark.parametrize(
    ("statuses", "expected"),
    [
        ([], "incomplete"),
        (["dry_run"], "dry_run"),
        (["complete", "dry_run"], "complete"),
        (["failed"], "failed"),
        (["partial"], "incomplete"),
    ],
)
def test_aggregate_status(statuses: list[str], expected: str) -> None:
    assert aggregate_status(tuple(_run(status) for status in statuses)) == expected


def test_execution_rejects_empty_identity_and_nonpositive_repetition() -> None:
    with pytest.raises(ValueError, match="must not be empty"):
        EvaluationExecution(
            evaluation_run_id="",
            run_id="r",
            evaluation="e",
            repetition=1,
            status="complete",
        )
    with pytest.raises(ValueError, match="must be positive"):
        EvaluationExecution(
            evaluation_run_id="e",
            run_id="r",
            evaluation="e",
            repetition=0,
            status="complete",
        )
    with pytest.raises(ValueError, match="unsupported evaluation run schema"):
        EvaluationRun.from_dict({"schema": "wrong"})


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
