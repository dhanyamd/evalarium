from __future__ import annotations

from pathlib import Path

import pytest

from evalarium.experimental.gabriel.benchmarks.core.definition.benchmark import (
    Benchmark,
    Panel,
)
from evalarium.experimental.gabriel.benchmarks.core.execution.providers import (
    ManifestCaseProvider,
)


def test_panel_constructs_injected_case_provider() -> None:
    config = Panel.Config()
    config.case_provider = ManifestCaseProvider.Config()

    panel = config.make()

    assert isinstance(panel.case_provider, ManifestCaseProvider)
    assert panel.executor is None
    assert panel.evaluator is None


def test_benchmark_constructs_panel_bindings() -> None:
    panel = Panel.Config()
    panel.case_provider = ManifestCaseProvider.Config()
    config = Benchmark.Config()
    config.topic = Path("topic.json")
    config.panel_bindings["c/p"] = panel

    benchmark = config.make()

    assert benchmark.topic == Path("topic.json")
    assert list(benchmark.panel_bindings) == ["c/p"]
    assert isinstance(
        benchmark.panel_bindings["c/p"].case_provider,
        ManifestCaseProvider,
    )
    assert benchmark.panels == ()
    assert benchmark.cases == ()


def test_benchmark_keeps_the_evaluation_panel_and_case_slice() -> None:
    config = Benchmark.Config()
    config.topic = Path("topic.json")
    config.panels = ("c/p",)
    config.cases = ("a",)

    benchmark = config.make()

    assert benchmark.panels == ("c/p",)
    assert benchmark.cases == ("a",)


def test_benchmark_panel_binding_names_must_not_be_empty() -> None:
    config = Benchmark.Config()
    config.panel_bindings[" "] = Panel.Config()

    with pytest.raises(ValueError, match="panel binding names must not be empty"):
        config.make()


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
