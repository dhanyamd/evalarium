"""Typed data records, scoring reasons, and receipt helpers for local evals."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

import hashlib
import json
import math

from treekle import PlainTree, from_plain, to_plain


__all__ = [
    "MessageRecord",
    "Score",
    "ScoreReason",
    "TrialResult",
    "TrialStatus",
    "Validity",
    "append_trial_receipt",
    "sha256_resource",
    "sha256_text",
]


class TrialStatus(StrEnum):
    """Terminal lifecycle state of one executed trial."""

    PASSED = "passed"
    FAILED = "failed"
    BUDGET_EXHAUSTED = "budget_exhausted"
    INFRA_ERROR = "infra_error"


class Validity(StrEnum):
    """Whether the measurement reflects candidate behavior or infra failure."""

    VALID = "valid"
    INFRA_ERROR = "infra_error"


class ScoreReason(StrEnum):
    """Machine-readable attribution separating model outcomes from instrument bugs."""

    PASSED = "passed"
    FAILED = "failed"
    BUDGET_EXHAUSTED = "budget_exhausted"
    AGENT_ERROR = "agent_error"
    INVALID_OUTPUT = "invalid_output"
    SETUP_FAILED = "setup_failed"
    VERIFIER_FAILED = "verifier_failed"
    NO_TESTS_EXECUTED = "no_tests_executed"


@dataclass(frozen=True, slots=True, kw_only=True)
class Score:
    """Normalized verifier outcome for one trial."""

    value: float
    passed: bool
    reason: ScoreReason
    details: Mapping[str, PlainTree] = field(default_factory=dict[str, PlainTree])

    def __post_init__(self) -> None:
        if self.passed and not math.isfinite(self.value):
            raise ValueError("Passing scores must hold a finite float value.")


@dataclass(frozen=True, slots=True, kw_only=True)
class MessageRecord:
    """One agent-to-agent message delivered across a switchboard."""

    sender: str
    recipient: str
    content: str


@dataclass(frozen=True, slots=True, kw_only=True)
class TrialResult:
    """Complete self-contained record for one task x treatment x attempt run."""

    task_name: str
    treatment_name: str
    attempt: int
    status: TrialStatus
    validity: Validity
    score: Score
    duration_seconds: float
    usage_by_agent: Mapping[str, Mapping[str, float]] = field(
        default_factory=dict[str, Mapping[str, float]],
    )
    total_usage: Mapping[str, float] = field(default_factory=dict[str, float])
    messages: tuple[MessageRecord, ...] = ()
    skill_digests: Mapping[str, str] = field(default_factory=dict[str, str])
    prompt_digest: str | None = None
    artifacts: Mapping[str, str] = field(default_factory=dict[str, str])
    failure_reason: str | None = None

    def __post_init__(self) -> None:
        if not self.task_name.strip() or not self.treatment_name.strip():
            raise ValueError("task_name and treatment_name must not be empty.")
        if self.attempt < 0:
            raise ValueError("attempt must be non-negative.")

    @property
    def counted(self) -> bool:
        """Whether this trial reflects candidate behavior rather than infra error."""
        return self.validity is Validity.VALID

    def as_dict(self) -> dict[str, PlainTree]:
        """Serialize this trial result into a JSON-safe Treekle dictionary."""
        payload = from_plain(to_plain(self, target=type(self)), dict[str, PlainTree])
        return {"schema": "evalarium.dhanya.trial_result.v1", **payload}


def sha256_text(text: str) -> str:
    """Compute a deterministic SHA-256 hex digest for UTF-8 text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_resource(resource: Path | str) -> str:
    """Digest an inline prompt/skill string or UTF-8 file resource."""
    if isinstance(resource, Path):
        if resource.is_file():
            return hashlib.sha256(resource.read_bytes()).hexdigest()
        return sha256_text(str(resource))
    return sha256_text(resource)


def append_trial_receipt(path: Path, result: TrialResult) -> None:
    """Append one serialized trial result as an atomic JSONL line."""
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(result.as_dict(), sort_keys=True) + "\n"
    with path.open("a", encoding="utf-8") as handle:
        handle.write(line)
