"""Local task, verifier, treatment-matrix, and session-replay evaluation core."""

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
from evalarium.experimental.dhanya.replay import (
    SessionEvent,
    SessionTranscript,
    load_sagent_jsonl,
    load_session,
    load_trackinizer_json,
    regrade_trial_result,
    regrade_workspace,
    session_to_task_spec,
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
    "SessionEvent",
    "SessionTranscript",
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
    "load_sagent_jsonl",
    "load_session",
    "load_trackinizer_json",
    "load_trial_receipts",
    "paired_cluster_diff",
    "pass_at_k",
    "regrade_trial_result",
    "regrade_workspace",
    "render_agent_prompt",
    "render_judge_prompt",
    "session_to_task_spec",
    "sha256_resource",
    "sha256_text",
]
