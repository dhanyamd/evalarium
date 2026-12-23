"""Task specification and isolated local trial orchestration over community.Campaign."""

from __future__ import annotations

from contextlib import ExitStack
from dataclasses import field
from pathlib import Path

import math
import tempfile
import time

from configgle import Fig, Makeable

from evalarium.experimental.community.campaign import Campaign
from evalarium.experimental.dhanya.contracts import Verifier, WorkspaceSetup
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
    _ACTIVE_BUDGET_SINK,
    _ACTIVE_BUS_SINK,
    LocalEnvironment,
    MessageBus,
    ResourceBudget,
)


__all__ = ["TaskSpec", "TrialRunner"]


class TaskSpec:
    """Self-contained evaluation task: fixture setup, prompt, skills, and verifier."""

    class Config(Fig["TaskSpec"]):
        """Typed Configgle specification for one evaluation task."""

        name: str = ""
        """Unique task identifier."""

        prompt: Path | str = ""
        """Optional task instruction prepended to participating agents."""

        setup: Makeable[WorkspaceSetup] | None = None
        """Optional fixture seeder populating the isolated working directory."""

        skills: dict[str, Path | str] = field(default_factory=dict[str, Path | str])
        """Optional task-provided skills registered onto the campaign."""

        verifier: Makeable[Verifier] | None = None
        """Required post-run verifier scoring the finished workspace."""

    def __init__(self, config: Config) -> None:
        if not config.name.strip():
            raise ValueError("TaskSpec requires a non-empty name.")
        if config.verifier is None:
            raise ValueError("TaskSpec requires a verifier.")
        self.name = config.name
        self.prompt = config.prompt
        self.setup = config.setup.make() if config.setup is not None else None
        self.skills = dict(config.skills)
        self.verifier = config.verifier.make()


class TrialRunner:
    """Executes one ``TaskSpec`` against a ``Campaign.Config`` in local isolation."""

    class Config(Fig["TrialRunner"]):
        """Configuration for local single-trial execution."""

        default_timeout_seconds: float = 60.0
        """Fallback wall-clock budget applied when a campaign omits ``budget``."""

        keep_workspace_dir: Path | None = None
        """Optional directory to keep trial workspaces instead of temp cleanup."""

    def __init__(self, config: Config) -> None:
        if config.default_timeout_seconds <= 0 or not math.isfinite(
            config.default_timeout_seconds,
        ):
            raise ValueError("default_timeout_seconds must be finite and positive.")
        self._default_timeout_seconds = config.default_timeout_seconds
        self._keep_workspace_dir = config.keep_workspace_dir

    def _allocate_dirs(
        self,
        stack: ExitStack,
        *,
        task_name: str,
        treatment_name: str,
        attempt: int,
    ) -> tuple[Path, Path, Path]:
        if self._keep_workspace_dir is not None:
            root = (
                self._keep_workspace_dir
                / f"{task_name}__{treatment_name}__attempt_{attempt}"
            )
            root.mkdir(parents=True, exist_ok=True)
        else:
            root = Path(
                stack.enter_context(
                    tempfile.TemporaryDirectory(prefix="evalarium_trial_"),
                ),
            )
        working_dir = root / "work"
        artifact_dir = root / "artifacts"
        working_dir.mkdir(parents=True, exist_ok=True)
        artifact_dir.mkdir(parents=True, exist_ok=True)
        return root, working_dir, artifact_dir

    def run_task(
        self,
        task: TaskSpec,
        campaign_config: Campaign.Config,
        *,
        treatment_name: str = "default",
        attempt: int = 0,
        receipt_path: Path | None = None,
    ) -> TrialResult:
        """Run setup -> campaign -> isolated verifier and return a TrialResult.

        Args:
            task: Self-contained task fixture, prompt, skills, and verifier.
            campaign_config: Base ``community.Campaign`` configuration template.
            treatment_name: Arm identifier recorded in the resulting receipt.
            attempt: Zero-based attempt index for repeated runs.
            receipt_path: Optional JSONL file where the receipt is appended.

        Returns:
            result: Complete ``TrialResult`` recording status, score, and telemetry.

        """
        started = time.perf_counter()
        with ExitStack() as stack:
            root_dir, working_dir, artifact_dir = self._allocate_dirs(
                stack,
                task_name=task.name,
                treatment_name=treatment_name,
                attempt=attempt,
            )
            result = self._execute_phases(
                task,
                campaign_config,
                root_dir=root_dir,
                working_dir=working_dir,
                artifact_dir=artifact_dir,
                treatment_name=treatment_name,
                attempt=attempt,
                started=started,
            )
        if receipt_path is not None:
            append_trial_receipt(receipt_path, result)
        return result

    def _execute_phases(
        self,
        task: TaskSpec,
        campaign_config: Campaign.Config,
        *,
        root_dir: Path,
        working_dir: Path,
        artifact_dir: Path,
        treatment_name: str,
        attempt: int,
        started: float,
    ) -> TrialResult:
        if task.setup is not None:
            try:
                task.setup.prepare(working_dir)
            except Exception as exc:  # noqa: BLE001 -- Setup errors are recorded as infra failures.
                return TrialResult(
                    task_name=task.name,
                    treatment_name=treatment_name,
                    attempt=attempt,
                    status=TrialStatus.INFRA_ERROR,
                    validity=Validity.INFRA_ERROR,
                    score=Score(
                        value=math.nan,
                        passed=False,
                        reason=ScoreReason.SETUP_FAILED,
                        details={"error": str(exc)},
                    ),
                    duration_seconds=time.perf_counter() - started,
                    failure_reason=f"setup_failed:{type(exc).__name__}:{exc}",
                )

        wired_config, skill_digests, prompt_digest = _prepare_campaign_config(
            task,
            campaign_config,
            root_dir=root_dir,
            working_dir=working_dir,
            default_timeout_seconds=self._default_timeout_seconds,
        )

        budgets: list[ResourceBudget] = []
        buses: list[MessageBus] = []
        budget_token = _ACTIVE_BUDGET_SINK.set(budgets)
        bus_token = _ACTIVE_BUS_SINK.set(buses)
        try:
            Campaign(wired_config).run()
        except BaseExceptionGroup as exc_group:
            usage_by_agent, total_usage, _, messages = _collect_telemetry(
                budgets,
                buses,
            )
            first = exc_group.exceptions[0]
            return TrialResult(
                task_name=task.name,
                treatment_name=treatment_name,
                attempt=attempt,
                status=TrialStatus.FAILED,
                validity=Validity.VALID,
                score=Score(
                    value=0.0,
                    passed=False,
                    reason=ScoreReason.AGENT_ERROR,
                    details={"error": f"{type(first).__name__}: {first}"},
                ),
                duration_seconds=time.perf_counter() - started,
                usage_by_agent=usage_by_agent,
                total_usage=total_usage,
                messages=messages,
                skill_digests=skill_digests,
                prompt_digest=prompt_digest,
                artifacts=_snapshot_artifacts(artifact_dir),
                failure_reason=f"agent_error:{type(first).__name__}:{first}",
            )
        finally:
            _ACTIVE_BUDGET_SINK.reset(budget_token)
            _ACTIVE_BUS_SINK.reset(bus_token)

        usage_by_agent, total_usage, exhausted_reason, messages = _collect_telemetry(
            budgets,
            buses,
        )
        artifacts = _snapshot_artifacts(artifact_dir)

        try:
            raw_score = task.verifier.verify(
                working_dir=working_dir,
                artifact_dir=artifact_dir,
            )
        except Exception as exc:  # noqa: BLE001 -- Verifier crashes must not count as 0.0 candidate failures.
            return TrialResult(
                task_name=task.name,
                treatment_name=treatment_name,
                attempt=attempt,
                status=TrialStatus.INFRA_ERROR,
                validity=Validity.INFRA_ERROR,
                score=Score(
                    value=math.nan,
                    passed=False,
                    reason=ScoreReason.VERIFIER_FAILED,
                    details={"error": f"{type(exc).__name__}: {exc}"},
                ),
                duration_seconds=time.perf_counter() - started,
                usage_by_agent=usage_by_agent,
                total_usage=total_usage,
                messages=messages,
                skill_digests=skill_digests,
                prompt_digest=prompt_digest,
                artifacts=artifacts,
                failure_reason=f"verifier_failed:{type(exc).__name__}:{exc}",
            )

        status, validity, final_score, failure_reason = _finalize_score(
            raw_score,
            exhausted_reason=exhausted_reason,
        )
        return TrialResult(
            task_name=task.name,
            treatment_name=treatment_name,
            attempt=attempt,
            status=status,
            validity=validity,
            score=final_score,
            duration_seconds=time.perf_counter() - started,
            usage_by_agent=usage_by_agent,
            total_usage=total_usage,
            messages=messages,
            skill_digests=skill_digests,
            prompt_digest=prompt_digest,
            artifacts=artifacts,
            failure_reason=failure_reason,
        )


def _prepare_campaign_config(
    task: TaskSpec,
    campaign_config: Campaign.Config,
    *,
    root_dir: Path,
    working_dir: Path,
    default_timeout_seconds: float,
) -> tuple[Campaign.Config, dict[str, str], str | None]:
    """Clone and wire ``campaign_config`` with isolated paths, skills, and budget."""
    cloned = campaign_config.copy_tree()
    cloned.base_dir = root_dir
    cloned.working_dir = working_dir

    if not cloned.environments:
        cloned.environments["workspace"] = LocalEnvironment.Config()
        for agent in cloned.agents.values():
            if not agent.environment:
                agent.environment = "workspace"

    if task.prompt:
        cloned.prompts.setdefault("task_prompt", task.prompt)
        for agent in cloned.agents.values():
            if "task_prompt" not in agent.prompts:
                agent.prompts = ("task_prompt", *agent.prompts)

    for key, resource in task.skills.items():
        cloned.skills.setdefault(key, resource)
        for agent in cloned.agents.values():
            if key not in agent.skills:
                agent.skills = (*agent.skills, key)

    if cloned.budget is None:
        cloned.budget = ResourceBudget.Config(timeout_seconds=default_timeout_seconds)

    skill_digests = {
        key: sha256_resource(resource)
        for key, resource in sorted(cloned.skills.items())
    }
    prompt_parts = [
        f"{key}:{sha256_resource(resource)}"
        for key, resource in sorted(cloned.prompts.items())
    ]
    prompt_digest = sha256_text("\n".join(prompt_parts)) if prompt_parts else None
    return cloned, skill_digests, prompt_digest


def _collect_telemetry(
    budgets: list[ResourceBudget],
    buses: list[MessageBus],
) -> tuple[
    dict[str, dict[str, float]],
    dict[str, float],
    str | None,
    tuple[MessageRecord, ...],
]:
    """Extract normalized usage, budget exhaustion, and switchboard messages."""
    if budgets:
        budget = budgets[-1]
        usage_by_agent = budget.usage_by_agent
        total_usage = budget.total_usage
        exhausted_reason = budget.exhausted_reason
    else:
        usage_by_agent: dict[str, dict[str, float]] = {}
        total_usage: dict[str, float] = {}
        exhausted_reason = None
    messages = buses[-1].messages if buses else ()
    return usage_by_agent, total_usage, exhausted_reason, messages


def _snapshot_artifacts(artifact_dir: Path) -> dict[str, str]:
    """Index files created inside ``artifact_dir`` by relative POSIX path."""
    return {
        path.relative_to(artifact_dir).as_posix(): str(path)
        for path in sorted(artifact_dir.rglob("*"))
        if path.is_file()
    }


def _finalize_score(
    score: Score,
    *,
    exhausted_reason: str | None,
) -> tuple[TrialStatus, Validity, Score, str | None]:
    """Map raw verifier output and budget state to terminal trial status."""
    if score.reason is ScoreReason.VERIFIER_FAILED:
        return TrialStatus.INFRA_ERROR, Validity.INFRA_ERROR, score, "verifier_failed"
    if score.passed:
        return TrialStatus.PASSED, Validity.VALID, score, None
    if exhausted_reason is not None:
        exhausted_score = Score(
            value=score.value,
            passed=False,
            reason=ScoreReason.BUDGET_EXHAUSTED,
            details={**dict(score.details), "budget_reason": exhausted_reason},
        )
        return (
            TrialStatus.BUDGET_EXHAUSTED,
            Validity.VALID,
            exhausted_score,
            exhausted_reason,
        )
    return TrialStatus.FAILED, Validity.VALID, score, str(score.reason)
