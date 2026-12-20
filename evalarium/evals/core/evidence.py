"""Typed evidence contracts shared across evaluation stages."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from treekle import from_plain, to_plain


@dataclass(frozen=True, slots=True)
class CandidateManifest:
    """Immutable campaign output contract consumed by benchmark adapters."""

    evaluation_id: str
    run_id: str
    campaign: str
    status: str
    artifacts: Mapping[str, Any] = field(default_factory=dict)
    metrics: Mapping[str, Any] = field(default_factory=dict)
    native_ids: Mapping[str, str] = field(default_factory=dict)
    native_revisions: Mapping[str, str] = field(default_factory=dict)
    input_digests: Mapping[str, str] = field(default_factory=dict)
    provenance: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name, value in (
            ("evaluation_id", self.evaluation_id),
            ("run_id", self.run_id),
            ("campaign", self.campaign),
            ("status", self.status),
        ):
            if not value.strip():
                raise ValueError(f"candidate manifest {name} must not be empty")

    @classmethod
    def from_execution(
        cls,
        *,
        evaluation_id: str,
        campaign: str,
        run_id: str,
        execution: Any,
    ) -> CandidateManifest:
        """Build the boundary from a normalized campaign execution result."""
        return cls(
            evaluation_id=evaluation_id,
            run_id=run_id,
            campaign=campaign,
            status=execution.status,
            artifacts=dict(execution.artifacts),
            metrics=dict(execution.metrics),
            native_ids=dict(execution.native_ids),
            native_revisions=dict(execution.native_revisions),
            input_digests=dict(execution.input_digests),
            provenance=dict(execution.provenance),
        )

    def as_dict(self) -> dict[str, Any]:
        """Return a safe, untagged Treekle representation."""
        payload = to_plain(self, dialect="json", target=type(self))
        assert isinstance(payload, dict)
        return {"schema": "rekursiv.candidate_manifest.v1", **payload}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> CandidateManifest:
        """Load a manifest without importing types from its payload."""
        if data.get("schema") != "rekursiv.candidate_manifest.v1":
            raise ValueError("unsupported candidate manifest schema")
        cleaned = {key: value for key, value in data.items() if key != "schema"}
        return from_plain(cleaned, cls, allow_imports=False)


__all__ = ["CandidateManifest"]
