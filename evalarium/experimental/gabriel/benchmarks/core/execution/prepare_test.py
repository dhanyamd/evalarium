from __future__ import annotations

from typing import TYPE_CHECKING, cast

import json

import pytest

from evalarium.experimental.gabriel.benchmarks.core.definition.benchmark import (
    Benchmark,
    Panel,
)
from evalarium.experimental.gabriel.benchmarks.core.execution.prepare import (
    cases_for_benchmark_run,
    load_benchmark_from_config,
    panels_for_benchmark_run,
)
from evalarium.experimental.gabriel.benchmarks.core.manifest.facts import (
    BenchmarkCase,
    ProvenanceEntry,
    ResolvedBenchmark,
)


if TYPE_CHECKING:
    from pathlib import Path

    from treekle import PlainTree


def _write(path: Path, data: PlainTree) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def _topic(tmp_path: Path) -> Benchmark.Config:
    _write(
        tmp_path / "topic.json",
        {
            "name": "t",
            "objective": "to",
            "repo": "r",
            "topic": "t",
            "version": "0.1",
            "categories": [
                {
                    "name": "c",
                    "objective": "co",
                    "panels": [
                        {"name": "p", "objective": "p objective"},
                        {"name": "q", "objective": "q objective"},
                    ],
                    "provenance_refs": ["a"],
                    "metadata": {"k": 1},
                },
            ],
            "provenance": [{"id": "a", "kind": "k", "name": "n"}],
        },
    )
    topic = Benchmark.Config()
    topic.topic = tmp_path / "topic.json"
    topic.panel_bindings["c/p"] = Panel.Config()
    return topic


def test_load_benchmark_from_config_loads_the_topic(tmp_path: Path) -> None:
    benchmark = load_benchmark_from_config(_topic(tmp_path).make())

    assert (benchmark.name, benchmark.repo, benchmark.topic) == ("t", "r", "t")
    assert [panel.identity for panel in benchmark.panels] == ["c/p", "c/q"]
    (category,) = benchmark.categories
    assert (category.name, category.objective, category.provenance_refs) == (
        "c",
        "co",
        ("a",),
    )
    assert category.metadata == {"k": 1}
    assert category.panels == benchmark.panels
    assert benchmark.provenance == (ProvenanceEntry(id="a", kind="k", name="n"),)


def test_a_topic_needs_a_topic_file() -> None:
    with pytest.raises(ValueError, match="must declare a topic file"):
        load_benchmark_from_config(Benchmark.Config().make())


def test_a_topic_needs_panel_bindings(tmp_path: Path) -> None:
    _write(tmp_path / "topic.json", {"name": "t", "objective": "to"})
    config = Benchmark.Config()
    config.topic = tmp_path / "topic.json"

    with pytest.raises(ValueError, match="requires at least one panel binding"):
        load_benchmark_from_config(config.make())


def test_a_topic_rejects_unknown_panel_bindings(tmp_path: Path) -> None:
    config = _topic(tmp_path)
    config.panel_bindings["missing"] = Panel.Config()

    with pytest.raises(ValueError, match="binds unknown panels: missing"):
        load_benchmark_from_config(config.make())


def test_panels_for_benchmark_run_defaults_to_every_panel(tmp_path: Path) -> None:
    definition = load_benchmark_from_config(_topic(tmp_path).make())

    assert [panel.identity for panel in panels_for_benchmark_run(definition)] == [
        "c/p",
        "c/q",
    ]


def test_panels_for_benchmark_run_keeps_the_named_panels(tmp_path: Path) -> None:
    definition = load_benchmark_from_config(_topic(tmp_path).make())

    assert [
        panel.identity for panel in panels_for_benchmark_run(definition, ("c/p",))
    ] == ["c/p"]


def test_an_empty_panel_selection_is_refused() -> None:
    class _EmptyTopic:
        panels: tuple[()] = ()

    with pytest.raises(ValueError, match="contains no panels"):
        panels_for_benchmark_run(cast(ResolvedBenchmark, _EmptyTopic()))


def test_cases_for_benchmark_run_defaults_to_every_case() -> None:
    cases = (
        BenchmarkCase(case_id="a", panel="c/p"),
        BenchmarkCase(case_id="b", panel="c/p"),
    )

    assert cases_for_benchmark_run(cases, ()) == cases


def test_an_unknown_panel_is_refused(tmp_path: Path) -> None:
    definition = load_benchmark_from_config(_topic(tmp_path).make())

    with pytest.raises(ValueError, match="unknown benchmark panels: missing"):
        panels_for_benchmark_run(definition, ("missing",))


def test_cases_for_benchmark_run_keeps_the_named_cases() -> None:
    cases = (
        BenchmarkCase(case_id="a", panel="c/p"),
        BenchmarkCase(case_id="b", panel="c/p"),
    )

    assert [case.case_id for case in cases_for_benchmark_run(cases, ("b",))] == ["b"]


def test_an_unknown_case_is_refused() -> None:
    cases = (BenchmarkCase(case_id="a", panel="c/p"),)

    with pytest.raises(ValueError, match="unknown benchmark cases: missing"):
        cases_for_benchmark_run(cases, ("missing",))


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
