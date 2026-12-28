"""Plain-data records for one evaluation protocol execution.

An ``Evaluation`` config describes one complete experiment. An
``EvaluationRun`` is an aggregate expansion across named evaluations and repetitions. The
records keep references to per-run receipts; they do not copy native Sagent,
KnowOp, Trackinizer, or PriML data.
"""
# pyright: reportAny=false, reportExplicitAny=false, reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownVariableType=false

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from treekle import from_plain

from evalarium.experimental.gabriel.evals.core.evidence.receipts import RunReceipt
from evalarium.experimental.gabriel.shared.lib.files import write_json


if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping


@dataclass(frozen=True, slots=True, kw_only=True)
class EvaluationExecution:
    """One named evaluation/repetition cell in an aggregate run."""

    evaluation_run_id: str
    run_id: str
    evaluation: str
    repetition: int
    status: str
    receipt: RunReceipt | None = field(default=None, repr=False, compare=False)
    receipt_ref: str | None = None
    failure_reason: str | None = None

    def __post_init__(self) -> None:
        for name, value in (
            ("evaluation_run_id", self.evaluation_run_id),
            ("run_id", self.run_id),
            ("evaluation", self.evaluation),
            ("status", self.status),
        ):
            if not value.strip():
                raise ValueError(f"evaluation execution {name} must not be empty")
        if self.repetition < 1:
            raise ValueError("evaluation execution repetition must be positive")

    def as_dict(self) -> dict[str, Any]:
        """Return only orchestration identity and receipt references.

        The terminal receipt remains the per-run source of truth.  Keeping its
        path/reference here avoids writing the same receipt into an aggregate
        evaluation record a second time.

        Returns:
          record: Treekle-safe evaluation-execution fields.

        """
        return {
            "evaluation_run_id": self.evaluation_run_id,
            "run_id": self.run_id,
            "evaluation": self.evaluation,
            "repetition": self.repetition,
            "status": self.status,
            "receipt_ref": self.receipt_ref,
            "failure_reason": self.failure_reason,
        }


@dataclass(frozen=True, slots=True, kw_only=True)
class EvaluationRun:  # pragma: no cover -- persisted run receipt boundary.
    """Aggregate identity for one concrete evaluation protocol execution."""

    evaluation: str
    run_id: str
    status: str
    executions: tuple[EvaluationExecution, ...] = ()
    config_sha256: str | None = None

    def __post_init__(self) -> None:
        for name, value in (
            ("evaluation", self.evaluation),
            ("run_id", self.run_id),
            ("status", self.status),
        ):
            if not value.strip():
                raise ValueError(f"evaluation run {name} must not be empty")

    @property
    def receipts(self) -> tuple[RunReceipt, ...]:
        """Return completed per-evaluation receipts held by this process."""
        return tuple(
            item.receipt for item in self.executions if item.receipt is not None
        )

    def as_dict(self) -> dict[str, Any]:
        """Return a Treekle-safe aggregate without duplicating receipts.

        Returns:
          record: Treekle-safe evaluation-run fields.

        """
        return {
            "schema": "rekursiv.evaluation_run.v1",
            "evaluation": self.evaluation,
            "run_id": self.run_id,
            "status": self.status,
            "config_sha256": self.config_sha256,
            "executions": [item.as_dict() for item in self.executions],
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> EvaluationRun:
        """Read an aggregate record without importing executable objects."""
        if data.get("schema") != "rekursiv.evaluation_run.v1":
            raise ValueError("unsupported evaluation run schema")
        cleaned = {key: value for key, value in data.items() if key != "schema"}
        return from_plain(cleaned, cls, allow_imports=False)

    def write(self, destination: str | Path) -> Path:
        """Write the aggregate orchestration record as JSON."""
        return write_json(Path(destination), self.as_dict())


def aggregate_status(runs: Iterable[EvaluationExecution]) -> str:
    """Derive an aggregate status without hiding partial failures.

    Args:
      runs: Independent evaluation executions contributing to the aggregate.

    Returns:
      status: Aggregate status preserving failures and incomplete runs.

    """
    items = tuple(runs)
    if not items:
        return "incomplete"
    if all(item.status == "dry_run" for item in items):
        return "dry_run"
    if all(item.status in {"complete", "dry_run"} for item in items):
        return "complete"
    if any(item.status == "failed" for item in items):
        return "failed"
    return "incomplete"


__all__ = ["EvaluationExecution", "EvaluationRun", "aggregate_status"]
