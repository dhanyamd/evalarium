"""Configgle recipe for one reusable benchmark.

The catalog owns the topic file and the panel bindings. An evaluation
attaches its own copy of that benchmark and may name the panels and cases
it measures.
"""

from __future__ import annotations

from collections.abc import MutableMapping
from dataclasses import field
from pathlib import Path

from configgle import Fig, Makeable

from evalarium.experimental.gabriel.benchmarks.core.execution.contracts import (
    BenchmarkCaseProvider,
    BenchmarkEvaluator,
    BenchmarkExecutor,
)


class Benchmark:
    """Constructed catalog recipe for one benchmark."""

    class Config(Fig["Benchmark"]):
        topic: Path | None = None
        """Path to this benchmark's ``topic.json``."""

        panel_bindings: MutableMapping[str, Makeable["Panel"]] = field(
            default_factory=dict[str, Makeable["Panel"]],
        )
        """Executor, evaluator, and case provider for each panel identity."""

        panels: tuple[str, ...] = ()
        """Panel identities to measure. Empty means every panel."""

        cases: tuple[str, ...] = ()
        """Case IDs to measure. Empty means every case on the selected panels."""

    def __init__(self, config: Config) -> None:
        self.topic = config.topic
        self.panel_bindings = {
            name: item.make() for name, item in config.panel_bindings.items()
        }
        self.panels = tuple(config.panels)
        self.cases = tuple(config.cases)
        if any(not name.strip() for name in self.panel_bindings):
            raise ValueError(
                "benchmark panel binding names must not be empty",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )


class Panel:
    """Catalog execution binding for one research-substrate panel."""

    class Config(Fig["Panel"]):
        executor: Makeable[BenchmarkExecutor] | None = None
        """Injected panel executor."""

        evaluator: Makeable[BenchmarkEvaluator] | None = None
        """Injected panel evaluator."""

        case_provider: Makeable[BenchmarkCaseProvider] | None = None
        """Loader for the panel's case identities."""

    def __init__(self, config: Config) -> None:
        self.executor = config.executor.make() if config.executor is not None else None
        self.evaluator = (
            config.evaluator.make() if config.evaluator is not None else None
        )
        self.case_provider = (
            config.case_provider.make() if config.case_provider is not None else None
        )


__all__ = ["Benchmark", "Panel"]
