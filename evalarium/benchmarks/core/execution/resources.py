"""Standardized resource accounting phases for benchmark execution."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from treekle import to_plain


RESOURCE_PHASE_NAMES = ("ingest", "maintenance", "retrieve", "answer", "judge")


@dataclass(frozen=True, slots=True)
class PhaseCost:
    """Measured resource consumption for a single benchmark phase."""

    tokens_in: int | None = None
    tokens_out: int | None = None
    usd: float | None = None
    wall_seconds: float | None = None
    calls: int | None = None

    def as_dict(self) -> dict[str, int | float | None]:
        """Serialize this phase cost to an untagged JSON-safe dictionary."""
        payload = to_plain(self, dialect="json", target=type(self))
        assert isinstance(payload, dict)
        return payload


@dataclass(frozen=True, slots=True)
class ResourcePhases:
    """Structured resource breakdown matching Doc 19/20 phase keys.

    Missing measurements stay ``None`` (never coerced to zero).
    """

    ingest: PhaseCost = field(default_factory=PhaseCost)
    maintenance: PhaseCost = field(default_factory=PhaseCost)
    retrieve: PhaseCost = field(default_factory=PhaseCost)
    answer: PhaseCost = field(default_factory=PhaseCost)
    judge: PhaseCost = field(default_factory=PhaseCost)
    storage_bytes: int | None = None
    extra: Mapping[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Serialize this record to a JSON-safe dictionary."""
        payload = to_plain(self, dialect="json", target=type(self))
        assert isinstance(payload, dict)
        if not self.extra:
            payload.pop("extra", None)
        return {"schema": "rekursiv.resource_phases.v1", **payload}


__all__ = ["RESOURCE_PHASE_NAMES", "PhaseCost", "ResourcePhases"]
