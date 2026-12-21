"""Stable receipts for one concrete campaign execution.

Serialized with ``treekle`` (Rust core) using ``allow_imports=False`` so
receipt inspection never executes module imports from untrusted payloads.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import json
import warnings

from treekle import ReadError, from_plain, to_plain

from evalarium.campaigns.core.evidence.artifacts import write_json


if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class RunReceipt:
    """Execution facts, kept separate from scientific interpretation."""

    campaign_id: str
    run_id: str
    status: str
    native_revisions: Mapping[str, str] = field(default_factory=dict)
    input_digests: Mapping[str, str] = field(default_factory=dict)
    treatment: str | None = None
    native_ids: Mapping[str, str] = field(default_factory=dict)
    artifacts: Mapping[str, Any] = field(default_factory=dict)
    metrics: Mapping[str, Any] = field(default_factory=dict)
    failure_reason: str | None = None
    eval_id: str | None = None
    provenance: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.campaign_id.strip() or not self.run_id.strip():
            raise ValueError("receipt campaign_id and run_id must not be empty")
        if not self.status.strip():
            raise ValueError("receipt status must not be empty")

    def as_dict(self) -> dict[str, Any]:
        """Serialize this receipt to an untagged JSON-safe dictionary."""
        payload = to_plain(self, dialect="json", target=type(self))
        assert isinstance(payload, dict)
        return {
            "schema": "rekursiv.run_receipt.v1",
            "campaign_id": self.campaign_id,
            "run_id": self.run_id,
            "status": self.status,
            "native_revisions": payload.get("native_revisions", {}),
            "input_digests": payload.get("input_digests", {}),
            "treatment": self.treatment,
            "native_ids": payload.get("native_ids", {}),
            "artifacts": payload.get("artifacts", {}),
            "metrics": payload.get("metrics", {}),
            "failure_reason": self.failure_reason,
            "eval_id": self.eval_id,
            "provenance": payload.get("provenance", {}),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> RunReceipt:
        """Load a receipt via treekle with ``allow_imports=False``."""
        cleaned = {key: value for key, value in data.items() if key != "schema"}
        return from_plain(cleaned, cls, allow_imports=False)

    def write(self, destination: str | Path) -> Path:
        """Write this receipt as JSON to ``destination``."""
        return write_json(destination, self.as_dict())


def load_receipts(directory: Path) -> tuple[RunReceipt, ...]:
    """Load standard receipts from a staged eval output directory.

    Uses ``treekle.from_plain(..., allow_imports=False)`` and warns with the
    exact ``FieldPath`` failures on malformed receipts instead of silently
    discarding them.
    """
    if not directory.exists():
        return ()
    receipts: list[RunReceipt] = []
    for path in sorted(directory.glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if (
            not isinstance(payload, dict)
            or payload.get("schema") != "rekursiv.run_receipt.v1"
        ):
            continue
        try:
            receipts.append(RunReceipt.from_dict(payload))
        except ReadError as error:
            bad_paths = ", ".join(".".join(map(str, p)) or "<root>" for p in error.bad)
            warnings.warn(
                f"invalid receipt {path}: {bad_paths}",
                UserWarning,
                stacklevel=2,
            )
    return tuple(receipts)


def merge_receipts(*groups: Iterable[RunReceipt]) -> tuple[RunReceipt, ...]:
    """Merge staged receipts while preserving independent repetitions."""
    merged: dict[tuple[str | None, str], RunReceipt] = {}
    for group in groups:
        for receipt in group:
            merged[(receipt.treatment, receipt.run_id)] = receipt
    return tuple(merged.values())


__all__ = ["RunReceipt", "load_receipts", "merge_receipts"]
