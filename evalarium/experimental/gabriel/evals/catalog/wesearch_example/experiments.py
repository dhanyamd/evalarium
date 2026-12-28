"""Configgle experiment factories for the WeSearch example."""

from __future__ import annotations

from pathlib import Path
from typing import Final

from evalarium.experimental.gabriel.benchmarks.catalog.wesearch.configs import (
    agentic_research,
    web_knowledge_access,
)
from evalarium.experimental.gabriel.campaigns.catalog.oscillator.campaign import (
    oscillator as oscillator_campaign,
)
from evalarium.experimental.gabriel.campaigns.core.execution.executor import (
    KnowOpExecutor,
)
from evalarium.experimental.gabriel.evals.core import Evaluation
from evalarium.experimental.gabriel.shared.prompts import Prompt
from evalarium.experimental.gabriel.shared.runtime import TrackinizerGraph


_CWD: Final[Path] = Path(__file__).resolve().parent
_BLOCKS: Final[Path] = _CWD.parents[2] / "shared" / "prompts" / "blocks"
_QUESTIONS_PATH: Final[Path] = _CWD / "inputs" / "questions.json"


def webmainbench() -> Evaluation.Config:
    """Library layer: measure WeSearch HTML extraction on WebMainBench."""
    evaluation = Evaluation.Config()

    evaluation.benchmarks = (web_knowledge_access(),)
    return evaluation


def wcxb() -> Evaluation.Config:
    """Sagent layer: fetch WCXB pages, then score both WeSearch benchmarks."""
    evaluation = Evaluation.Config()

    evaluation.benchmarks = (web_knowledge_access(), agentic_research())
    evaluation.executor = KnowOpExecutor.Config()
    evaluation.runtime.budget.max_duration_seconds = 360
    evaluation.runtime.sagent.model_provider = "openai-sub"
    evaluation.runtime.sagent.model = "luna-6.0"
    evaluation.runtime.sagent.effort = "low"

    prompt = evaluation.prompt = Prompt.Config()
    prompt.blocks["wcxb"] = _CWD / "prompts" / "wcxb.md"
    evaluation.inputs = (_QUESTIONS_PATH,)
    evaluation.skills = ("knowop-run",)
    evaluation.runtime.knowop.session_environment["WESEARCH_QUESTIONS_PATH"] = str(
        _QUESTIONS_PATH,
    )
    evaluation.session_paths["WESEARCH_RESULT_DIR"] = "wcxb-pages"
    return evaluation


def oscillator() -> Evaluation.Config:
    """Campaign layer: Oscillator hillclimb with WeSearch available."""
    evaluation = Evaluation.Config()

    campaign = oscillator_campaign()
    evaluation.campaigns["oscillator"] = campaign
    evaluation.runtime.budget.max_duration_seconds = 480
    evaluation.runtime.sagent.model_provider = "openai-sub"
    evaluation.runtime.sagent.model = "luna-6.0"
    evaluation.runtime.sagent.effort = "medium"

    graph = evaluation.runtime.trackinizer.graph = TrackinizerGraph.Config()
    graph.name = "oscillator"
    evaluation.runtime.trackinizer.final_export = True

    prompt = evaluation.prompt = Prompt.Config()
    prompt.blocks["topology"] = _BLOCKS / "topologies" / "recursive_swarm.md"
    prompt.blocks["policy"] = _BLOCKS / "policies" / "execution_coordination.md"
    prompt.blocks["deadline"] = _BLOCKS / "policies" / "deadline.md"
    prompt.blocks["evaluation"] = _CWD / "prompts" / "oscillator.md"
    evaluation.skills = (
        "trax",
        "trax-issue",
        "trax-experiment",
        "trax-belief",
        "trax-codechange",
        "trax-websearch",
        "trax-webresult",
        "trax-paper",
        "priml",
        "configgle",
        "knowop-run",
    )
    return evaluation


def protocol() -> tuple[Evaluation.Config, Evaluation.Config, Evaluation.Config]:
    """Return the WebMainBench, WCXB, and Oscillator WeSearch evaluations."""
    return webmainbench(), wcxb(), oscillator()


__all__ = ["oscillator", "protocol", "wcxb", "webmainbench"]
