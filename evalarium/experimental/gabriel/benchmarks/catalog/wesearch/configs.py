"""Configgle definitions for the live WeSearch benchmark topics."""

# house-ignore[returns-section] -- Config constructors expose declarative benchmark objects whose fields document their output.

from __future__ import annotations

from pathlib import Path
from typing import Final

from evalarium.experimental.gabriel.benchmarks.catalog.wesearch.agentic_research.native import (
    WcxbEvaluator,
    WcxbExecutor,
)
from evalarium.experimental.gabriel.benchmarks.catalog.wesearch.web_knowledge_access.native import (
    WebMainBenchEvaluator,
    WebMainBenchExecutor,
)
from evalarium.experimental.gabriel.benchmarks.core.definition.benchmark import (
    Benchmark,
    Panel,
)
from evalarium.experimental.gabriel.benchmarks.core.execution import (
    ManifestCaseProvider,
)


_CWD: Final[Path] = Path(__file__).resolve().parent


def web_knowledge_access() -> Benchmark.Config:
    """Measure WeSearch HTML extraction on WebMainBench."""
    config = Benchmark.Config()
    config.topic = _CWD / "web_knowledge_access" / "topic.json"
    panel = Panel.Config()
    panel.case_provider = ManifestCaseProvider.Config()
    panel.executor = WebMainBenchExecutor.Config()
    panel.evaluator = WebMainBenchEvaluator.Config()
    config.panel_bindings["retrieval/webmainbench"] = panel
    return config


def agentic_research() -> Benchmark.Config:
    """Score Sagent WCXB page reports from a session report."""
    config = Benchmark.Config()
    config.topic = _CWD / "agentic_research" / "topic.json"
    panel = Panel.Config()
    panel.case_provider = ManifestCaseProvider.Config()
    panel.executor = WcxbExecutor.Config()
    panel.evaluator = WcxbEvaluator.Config()
    config.panel_bindings["fetch/wcxb"] = panel
    return config


__all__ = ["agentic_research", "web_knowledge_access"]
