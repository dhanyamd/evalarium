"""Domain-neutral orchestration for executing a declared benchmark.

The runner owns lifecycle, identity, and failure normalization.  Panel
executors and evaluators own all domain-specific execution and scoring.  No
synthetic executor is part of this package; tests and benchmark packages
provide real executors and evaluators or deterministic fixtures at the
boundary.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from evalarium.experimental.gabriel.benchmarks.core.execution.contracts import (
    BenchmarkCaseProvider,
    BenchmarkEvaluator,
    BenchmarkExecutionResult,
    BenchmarkExecutor,
    CaseEvaluationResult,
)
from evalarium.experimental.gabriel.benchmarks.core.execution.report import (
    BenchmarkReport,
    build_benchmark_report,
    case_identity,
)
from evalarium.experimental.gabriel.benchmarks.core.manifest.facts import (
    ResolvedBenchmark,
)


if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from evalarium.experimental.gabriel.benchmarks.core.manifest.facts import (
        BenchmarkCase,
        PanelDefinition,
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class BenchmarkRun:
    """Case results and aggregate report from one benchmark invocation."""

    definition: ResolvedBenchmark
    results: tuple[CaseEvaluationResult, ...]
    report: BenchmarkReport


def run_benchmark(
    definition: ResolvedBenchmark,
    *,
    executors: Mapping[str, BenchmarkExecutor],
    evaluators: Mapping[str, BenchmarkEvaluator],
    candidate: Mapping[str, object] | None = None,
    runtime: Mapping[str, object] | None = None,
    panels: Iterable[PanelDefinition] | None = None,
    case_providers: Mapping[str, BenchmarkCaseProvider] | None = None,
) -> BenchmarkRun:
    """Execute all selected panel cases and produce a deterministic report.

    Executors and evaluators are looked up by qualified panel identity, then by
    the local panel name, so benchmark packages can share names across
    categories without importing native systems into the core. An executor or
    evaluator exception becomes an invalid result for each affected case rather
    than aborting the run.

    Args:
      definition: The benchmark to run.
      executors: Each panel's executor, by identity or name.
      evaluators: Each panel's evaluator, by identity or name.
      candidate: The system under test.
      runtime: Run-wide settings.
      panels: The panels to run; all of the definition's by default.
      case_providers: Panels whose cases come from a provider, by identity or
        name; the rest run their declared cases.

    Returns:
      run: Every case result and their report.

    """
    candidate = candidate or {}
    runtime = runtime or {}
    case_providers = case_providers or dict[str, BenchmarkCaseProvider]()
    expected_cases: list[str] = []
    results: list[CaseEvaluationResult] = []
    for panel in definition.panels if panels is None else panels:
        provider = case_providers.get(panel.identity) or case_providers.get(panel.name)
        cases = (
            panel.cases
            if provider is None
            else tuple(provider.cases(panel=panel, runtime=runtime))
        )
        expected_cases.extend(
            case_identity(panel.identity, case.case_id) for case in cases
        )
        results.extend(
            _run_panel(
                definition,
                panel,
                cases,
                executor=executors.get(panel.identity) or executors.get(panel.name),
                evaluator=evaluators.get(panel.identity) or evaluators.get(panel.name),
                candidate=candidate,
                runtime=runtime,
            ),
        )
    return BenchmarkRun(
        definition=definition,
        results=tuple(results),
        report=build_benchmark_report(
            definition,
            results,
            expected_cases=expected_cases,
        ),
    )


def _run_panel(
    definition: ResolvedBenchmark,
    panel: PanelDefinition,
    cases: tuple[BenchmarkCase, ...],
    *,
    executor: BenchmarkExecutor | None,
    evaluator: BenchmarkEvaluator | None,
    candidate: Mapping[str, object],
    runtime: Mapping[str, object],
) -> list[CaseEvaluationResult]:
    """Run one panel's selected cases through its executor and evaluator."""
    if executor is None or evaluator is None:
        missing: list[str] = []
        if executor is None:
            missing.append("executor")
        if evaluator is None:
            missing.append("evaluator")
        reason = f"panel {' and '.join(missing)} not registered"
        return [_unavailable_result(definition, panel, case, reason) for case in cases]
    try:
        execution = executor.execute_panel(
            panel=panel,
            cases=cases,
            candidate=candidate,
            runtime=runtime,
        )
        _require(execution, BenchmarkExecutionResult, "executor")
        scored = tuple(
            evaluator.evaluate_panel(panel=panel, cases=cases, execution=execution),
        )
        for result in scored:
            _require(result, CaseEvaluationResult, "evaluator")
        by_case = _by_case(scored)
    except Exception as error:  # noqa: BLE001 -- An executor or evaluator failure fails its cases.
        return [_failed_result(definition, panel, case, str(error)) for case in cases]
    return [
        _with_panel_identity(by_case[case.case_id], panel)
        if case.case_id in by_case
        else _failed_result(
            definition,
            panel,
            case,
            "panel evaluator omitted the declared case",
        )
        for case in cases
    ]


def _by_case(scored: Iterable[CaseEvaluationResult]) -> dict[str, CaseEvaluationResult]:
    """Index an evaluator's results by case id, refusing duplicates."""
    results = tuple(scored)
    by_case = {result.case_id: result for result in results}
    if len(by_case) != len(results):
        raise ValueError(
            "panel evaluator returned duplicate case ids",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
        )
    return by_case


def _require(value: object, kind: type, name: str) -> None:
    """Reject an executor or evaluator return value of the wrong type."""
    if not isinstance(value, kind):
        raise TypeError(f"{name} must return {kind.__name__}")


def _with_panel_identity(
    result: CaseEvaluationResult,
    panel: PanelDefinition,
) -> CaseEvaluationResult:
    """Apply the qualified panel identity and provenance to evaluator output."""
    if result.panel == panel.identity:
        return result
    return replace(
        result,
        panel=panel.identity,
        provenance={
            **result.provenance,
            "panel_provenance_refs": panel.provenance_refs,
        },
    )


def _failed_result(
    definition: ResolvedBenchmark,
    panel: PanelDefinition,
    case: BenchmarkCase,
    reason: str,
) -> CaseEvaluationResult:
    """Return an invalid result for a case that could not be scored."""
    return CaseEvaluationResult(
        benchmark=definition.name,
        panel=panel.identity,
        case_id=case.case_id,
        split=case.split,
        status="failed",
        validity="invalid",
        provenance={"panel_provenance_refs": panel.provenance_refs},
        failure_reason=reason
        or "panel execution failure",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
    )


def _unavailable_result(
    definition: ResolvedBenchmark,
    panel: PanelDefinition,
    case: BenchmarkCase,
    reason: str,
) -> CaseEvaluationResult:
    """Return an unavailable result when a panel has no execution binding."""
    return CaseEvaluationResult(
        benchmark=definition.name,
        panel=panel.identity,
        case_id=case.case_id,
        split=case.split,
        status="unavailable",
        validity="invalid",
        provenance={
            "panel_provenance_refs": panel.provenance_refs,
            "availability": "unconfigured",
        },
        failure_reason=reason,
    )


__all__ = ["BenchmarkRun", "run_benchmark"]
