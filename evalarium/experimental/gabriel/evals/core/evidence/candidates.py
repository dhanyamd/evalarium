"""Typed evidence contracts shared across evaluation stages."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from treekle import PlainTree, from_plain

from evalarium.experimental.gabriel.shared.lib.records import PlainRecord, plain_dict


if TYPE_CHECKING:
    from evalarium.experimental.gabriel.evals.core.execution.contracts import (
        ExecutionResult,
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class CandidateManifest:
    """Immutable campaign output contract consumed by panel executors."""

    evaluation_id: str
    run_id: str
    campaign: str
    status: str
    artifacts: PlainRecord = field(default_factory=dict[str, PlainTree])
    metrics: PlainRecord = field(default_factory=dict[str, PlainTree])
    native_ids: Mapping[str, str] = field(default_factory=dict[str, str])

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
        execution: ExecutionResult,
    ) -> CandidateManifest:
        """Build the boundary from a normalized campaign execution result.

        Args:
          evaluation_id: The evaluation.
          campaign: The campaign that produced the candidate.
          run_id: The campaign run.
          execution: Its result.

        Returns:
          manifest: The result's status, artifacts, metrics, and native ids.

        """
        return cls(
            evaluation_id=evaluation_id,
            run_id=run_id,
            campaign=campaign,
            status=execution.status,
            artifacts=execution.artifacts,
            metrics=execution.metrics,
            native_ids=execution.native_ids,
        )

    def as_dict(self) -> dict[str, PlainTree]:
        """Return a safe, untagged representation.

        Returns:
          payload: Its schema, then its non-default fields by name.

        """
        payload = plain_dict(self)
        return {"schema": "rekursiv.candidate_manifest.v1", **payload}

    @classmethod
    def from_dict(cls, data: Mapping[str, PlainTree]) -> CandidateManifest:
        """Read a manifest ``as_dict`` wrote.

        Args:
          data: The serialized manifest.

        Returns:
          manifest: The manifest.

        Raises:
          ValueError: If the schema is not the candidate manifest's.

        """
        if data.get("schema") != "rekursiv.candidate_manifest.v1":
            raise ValueError(
                "unsupported candidate manifest schema",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        return from_plain({key: data[key] for key in data if key != "schema"}, cls)


__all__ = ["CandidateManifest"]
