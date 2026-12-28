"""Stable boundaries between benchmark orchestration and panel executors.

A panel binds an executor and an evaluator. The runner passes the selected
cases together; one selected case is still one panel call.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

from treekle import PlainTree

from evalarium.experimental.gabriel.shared.lib.records import plain_dict


if TYPE_CHECKING:
    from evalarium.experimental.gabriel.benchmarks.core.manifest.facts import (
        BenchmarkCase,
        PanelDefinition,
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class BenchmarkExecutionResult:
    """Native execution facts before panel-specific evaluation."""

    status: str
    output: object = None
    artifacts: Mapping[str, PlainTree] = field(default_factory=dict[str, PlainTree])
    trace: Mapping[str, PlainTree] = field(default_factory=dict[str, PlainTree])
    native_ids: Mapping[str, str] = field(default_factory=dict[str, str])
    resource_usage: Mapping[str, PlainTree] = field(
        default_factory=dict[str, PlainTree],
    )
    provenance: Mapping[str, PlainTree] = field(default_factory=dict[str, PlainTree])
    failure_reason: str | None = None

    def __post_init__(self) -> None:
        if not self.status.strip():
            raise ValueError(
                "benchmark execution status must not be empty",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )


@dataclass(frozen=True, slots=True, kw_only=True)
class CaseEvaluationResult:
    """One evaluated case, independent of the native execution shape."""

    benchmark: str
    panel: str
    case_id: str
    split: str
    status: str
    validity: str = "valid"
    metrics: Mapping[str, PlainTree] = field(default_factory=dict[str, PlainTree])
    artifacts: Mapping[str, PlainTree] = field(default_factory=dict[str, PlainTree])
    trace: Mapping[str, PlainTree] = field(default_factory=dict[str, PlainTree])
    resource_usage: Mapping[str, PlainTree] = field(
        default_factory=dict[str, PlainTree],
    )
    provenance: Mapping[str, PlainTree] = field(default_factory=dict[str, PlainTree])
    failure_reason: str | None = None

    def __post_init__(self) -> None:
        for name, value in (
            ("benchmark", self.benchmark),
            ("panel", self.panel),
            ("case_id", self.case_id),
            ("split", self.split),
            ("status", self.status),
            ("validity", self.validity),
        ):
            if not value.strip():
                raise ValueError(f"benchmark case {name} must not be empty")

    @property
    def counted(self) -> bool:
        """Whether this result is valid and complete, so its metrics count."""
        return self.status in {"complete", "valid"} and self.validity == "valid"

    def as_dict(self) -> dict[str, PlainTree]:
        """Serialize this record to a JSON-safe dictionary.

        Returns:
          payload: Its schema, then its non-default fields by name.

        """
        payload = plain_dict(self)
        return {"schema": "rekursiv.case_evaluation_result.v1", **payload}


class BenchmarkExecutor(Protocol):
    """Native boundary that turns a panel's selected cases into an output."""

    def execute_panel(
        self,
        *,
        panel: PanelDefinition,
        cases: tuple[BenchmarkCase, ...],
        candidate: Mapping[str, object],
        runtime: Mapping[str, object],
    ) -> BenchmarkExecutionResult:
        """Execute the selected panel cases and return raw output.

        Args:
          panel: The panel to execute.
          cases: Its selected cases.
          candidate: The system under test.
          runtime: Run-wide settings.

        Returns:
          execution: The native output, before scoring.

        """
        ...


class BenchmarkEvaluator(Protocol):
    """Panel-owned boundary that turns native output into measurements."""

    def evaluate_panel(
        self,
        *,
        panel: PanelDefinition,
        cases: tuple[BenchmarkCase, ...],
        execution: BenchmarkExecutionResult,
    ) -> Iterable[CaseEvaluationResult]:
        """Score a native panel result into case-level measurements.

        Args:
          panel: The executed panel.
          cases: Its selected cases.
          execution: The panel's native output.

        Returns:
          results: One result per case.

        """
        ...


class BenchmarkCaseProvider(Protocol):
    """Materialize executable cases from a panel's declared case sources."""

    def cases(
        self,
        *,
        panel: PanelDefinition,
        runtime: Mapping[str, object],
    ) -> Iterable[BenchmarkCase]:
        """Return the cases available for this panel and runtime.

        Args:
          panel: The panel whose cases to materialize.
          runtime: Run-wide settings.

        Returns:
          cases: The panel's cases, in order.

        """
        ...


__all__ = [
    "BenchmarkCaseProvider",
    "BenchmarkEvaluator",
    "BenchmarkExecutionResult",
    "BenchmarkExecutor",
    "CaseEvaluationResult",
]
