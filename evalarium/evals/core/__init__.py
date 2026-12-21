"""Domain-neutral evaluation composition and execution contracts."""

from evalarium.evals.core.config import (
    BenchmarkRunExecutor,
    CollectorProtocol,
    CampaignBenchmarkPipelineExecutor,
    EvalComponent,
    Evaluation,
    ExecutionPlan,
    ExecutorProtocol,
    EvaluationProtocolRunner,
    IntegrationBinding,
    NoOpExecutor,
    PassthroughCollector,
    TreatmentSpec,
    TreatmentFactor,
)
from evalarium.evals.core.evidence import CandidateManifest
from evalarium.evals.core.reporting import EvaluationComparison, build_comparison

__all__ = [
    "CollectorProtocol",
    "CampaignBenchmarkPipelineExecutor",
    "CandidateManifest",
    "EvaluationComparison",
    "build_comparison",
    "BenchmarkRunExecutor",
    "EvalComponent",
    "Evaluation",
    "ExecutionPlan",
    "ExecutorProtocol",
    "EvaluationProtocolRunner",
    "IntegrationBinding",
    "NoOpExecutor",
    "PassthroughCollector",
    "TreatmentSpec",
    "TreatmentFactor",
]
