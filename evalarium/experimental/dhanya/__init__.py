"""Local task, isolated verifier, trial, and treatment-matrix evaluation core."""

from __future__ import annotations

from evalarium.experimental.dhanya.contracts import (
    CommandJudgeBackend,
    CommandVerifier,
    CompositeVerifier,
    DirectorySetup,
    FileArtifactVerifier,
    JudgeBackend,
    RubricJudgeVerifier,
    Verifier,
    WorkspaceSetup,
    render_judge_prompt,
)
from evalarium.experimental.dhanya.matrix import (
    MatrixReport,
    MatrixRunner,
    PairedComparison,
    TreatmentSpec,
    TreatmentSummary,
    load_trial_receipts,
)
from evalarium.experimental.dhanya.models import (
    MessageRecord,
    Score,
    ScoreReason,
    TrialResult,
    TrialStatus,
    Validity,
    append_trial_receipt,
    sha256_resource,
    sha256_text,
)
from evalarium.experimental.dhanya.runtime import (
    CommandAgent,
    LocalEnvironment,
    MessageBus,
    ResourceBudget,
    SubprocessShell,
    render_agent_prompt,
)
from evalarium.experimental.dhanya.stats import (
    BootstrapInterval,
    cluster_bootstrap_ci,
    paired_cluster_diff,
    pass_at_k,
)
from evalarium.experimental.dhanya.trial import TaskSpec, TrialRunner


__all__ = [
    "BootstrapInterval",
    "CommandAgent",
    "CommandJudgeBackend",
    "CommandVerifier",
    "CompositeVerifier",
    "DirectorySetup",
    "FileArtifactVerifier",
    "JudgeBackend",
    "LocalEnvironment",
    "MatrixReport",
    "MatrixRunner",
    "MessageBus",
    "MessageRecord",
    "PairedComparison",
    "ResourceBudget",
    "RubricJudgeVerifier",
    "Score",
    "ScoreReason",
    "SubprocessShell",
    "TaskSpec",
    "TreatmentSpec",
    "TreatmentSummary",
    "TrialResult",
    "TrialRunner",
    "TrialStatus",
    "Validity",
    "Verifier",
    "WorkspaceSetup",
    "append_trial_receipt",
    "cluster_bootstrap_ci",
    "load_trial_receipts",
    "paired_cluster_diff",
    "pass_at_k",
    "render_agent_prompt",
    "render_judge_prompt",
    "sha256_resource",
    "sha256_text",
]
