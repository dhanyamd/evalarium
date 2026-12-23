from __future__ import annotations

from pathlib import Path

import asyncio
import math

from configgle import Fig, Makes
from treekle import PlainTree, from_plain, json_loads

import pytest

from evalarium.experimental.community.campaign import Campaign
from evalarium.experimental.community.types import AgentConfig, AgentResources
from evalarium.experimental.dhanya.contracts import DirectorySetup, FileArtifactVerifier
from evalarium.experimental.dhanya.models import (
    Score,
    ScoreReason,
    TrialStatus,
    Validity,
    sha256_text,
)
from evalarium.experimental.dhanya.runtime import (
    LocalEnvironment,
    MessageBus,
    ResourceBudget,
)
from evalarium.experimental.dhanya.trial import TaskSpec, TrialRunner


class _ScriptedAgent:
    class Config(Makes["_ScriptedAgent"], AgentConfig):
        write_reward: str = ""
        charge_tokens: float = 0.0
        wait_forever: bool = False
        send_to: str = ""
        fail_with: str = ""
        write_artifact: str = ""
        expect_prompts: tuple[str, ...] = ()
        expect_skills: tuple[str, ...] = ()

    def __init__(self, config: Config) -> None:
        self._cfg = config

    async def run(self, name: str, *, resources: AgentResources) -> None:
        if self._cfg.expect_prompts:
            assert tuple(str(p) for p in resources.prompts) == self._cfg.expect_prompts
        if self._cfg.expect_skills:
            assert tuple(sorted(resources.skills)) == self._cfg.expect_skills
        if self._cfg.charge_tokens > 0:
            resources.budget.charge(self._cfg.charge_tokens, unit="tokens", agent=name)
        if self._cfg.send_to:
            resources.switchboard.send_message(
                f"from:{name}",
                sender=name,
                recipient=self._cfg.send_to,
            )
        if self._cfg.wait_forever:
            await asyncio.Event().wait()
        if self._cfg.fail_with:
            raise RuntimeError(self._cfg.fail_with)
        work = Path(resources.environment.working_dir)
        if self._cfg.write_reward:
            (work / "reward.txt").write_text(self._cfg.write_reward, encoding="utf-8")
        if self._cfg.write_artifact and resources.environment.base_dir is not None:
            art = Path(resources.environment.base_dir) / "artifacts" / "note.txt"
            art.write_text(self._cfg.write_artifact, encoding="utf-8")


class _ExplodingVerifier:
    class Config(Fig["_ExplodingVerifier"]):
        mode: str = "raise"

    def __init__(self, config: Config) -> None:
        self._mode = config.mode

    def verify(self, *, working_dir: Path, artifact_dir: Path) -> Score:
        del working_dir, artifact_dir
        if self._mode == "raise":
            raise RuntimeError("grader boom")
        return Score(value=math.nan, passed=False, reason=ScoreReason.VERIFIER_FAILED)


class _DummyBudget:
    class Config(Fig["_DummyBudget"]):
        pass

    def __init__(self, config: Config) -> None:
        del config

    def charge(self, amount: float, *, unit: str, agent: str) -> None:
        del amount, unit, agent

    async def exhausted(self) -> None:
        await asyncio.Event().wait()


def test_task_spec_and_runner_validate_configs():
    with pytest.raises(ValueError, match="name"):
        TaskSpec.Config(verifier=FileArtifactVerifier.Config()).make()
    with pytest.raises(ValueError, match="verifier"):
        TaskSpec.Config(name="t1").make()
    with pytest.raises(ValueError, match="default_timeout_seconds"):
        TrialRunner.Config(default_timeout_seconds=0.0).make()


def test_trial_runner_end_to_end_pass_telemetry_and_receipt(tmp_path: Path):
    src = tmp_path / "fixture"
    src.mkdir()
    (src / "seed.txt").write_text("hello", encoding="utf-8")

    task = TaskSpec.Config(
        name="fix_norm",
        prompt="fix the regression",
        setup=DirectorySetup.Config(source_dir=src),
        skills={"debug": "check logs"},
        verifier=FileArtifactVerifier.Config(filename="reward.txt"),
    ).make()

    campaign = Campaign.Config()
    campaign.prompts["extra"] = "verify carefully"
    campaign.switchboard = MessageBus.Config(peers=("ada", "bob"))
    campaign.agents["ada"] = _ScriptedAgent.Config(
        write_reward="1.0",
        charge_tokens=25.0,
        send_to="bob",
        write_artifact="trace",
        expect_prompts=("fix the regression",),
        expect_skills=("debug",),
    )
    campaign.agents["bob"] = _ScriptedAgent.Config(
        charge_tokens=5.0,
        prompts=("task_prompt", "extra"),
        skills=("debug",),
        expect_prompts=("fix the regression", "verify carefully"),
        expect_skills=("debug",),
    )

    receipt = tmp_path / "receipts.jsonl"
    runner = TrialRunner.Config(keep_workspace_dir=tmp_path / "kept").make()
    result = runner.run_task(
        task,
        campaign,
        treatment_name="with_skill",
        attempt=1,
        receipt_path=receipt,
    )

    expected_prompt_digest = sha256_text(
        f"extra:{sha256_text('verify carefully')}\n"
        f"task_prompt:{sha256_text('fix the regression')}",
    )
    assert result.status is TrialStatus.PASSED
    assert result.validity is Validity.VALID
    assert result.score.passed is True
    assert result.total_usage == {"tokens": 30.0}
    assert result.usage_by_agent == {"ada": {"tokens": 25.0}, "bob": {"tokens": 5.0}}
    assert len(result.messages) == 1
    assert "debug" in result.skill_digests
    assert result.prompt_digest == expected_prompt_digest
    assert "note.txt" in result.artifacts
    assert campaign.environments == {}
    assert campaign.prompts == {"extra": "verify carefully"}

    logged = from_plain(
        json_loads(receipt.read_text(encoding="utf-8").strip()),
        dict[str, PlainTree],
    )
    assert logged["status"] == "passed"


def test_trial_runner_attributes_setup_agent_budget_and_verifier_failures(
    tmp_path: Path,
):
    runner = TrialRunner.Config(default_timeout_seconds=5.0).make()

    bad_setup = TaskSpec.Config(
        name="broken_setup",
        setup=DirectorySetup.Config(source_dir=tmp_path / "missing"),
        verifier=FileArtifactVerifier.Config(filename="reward.txt"),
    ).make()
    base_campaign = Campaign.Config()
    base_campaign.agents["a"] = _ScriptedAgent.Config()
    setup_res = runner.run_task(bad_setup, base_campaign)
    assert setup_res.status is TrialStatus.INFRA_ERROR
    assert setup_res.validity is Validity.INFRA_ERROR
    assert setup_res.score.reason is ScoreReason.SETUP_FAILED

    crashing_campaign = Campaign.Config()
    crashing_campaign.agents["a"] = _ScriptedAgent.Config(fail_with="bad tool")
    normal_task = TaskSpec.Config(
        name="agent_crash",
        verifier=FileArtifactVerifier.Config(filename="reward.txt"),
    ).make()
    crash_res = runner.run_task(normal_task, crashing_campaign)
    assert crash_res.status is TrialStatus.FAILED
    assert crash_res.validity is Validity.VALID
    assert crash_res.score.reason is ScoreReason.AGENT_ERROR

    exhausted_campaign = Campaign.Config()
    exhausted_campaign.budget = ResourceBudget.Config(
        timeout_seconds=5.0,
        limits={"tokens": 5.0},
    )
    exhausted_campaign.agents["a"] = _ScriptedAgent.Config(
        charge_tokens=5.0,
        wait_forever=True,
    )
    budget_res = runner.run_task(normal_task, exhausted_campaign)
    assert budget_res.status is TrialStatus.BUDGET_EXHAUSTED
    assert budget_res.validity is Validity.VALID
    assert budget_res.score.reason is ScoreReason.BUDGET_EXHAUSTED
    assert budget_res.prompt_digest is None

    plain_fail_campaign = Campaign.Config()
    plain_fail_campaign.environments["custom"] = LocalEnvironment.Config()
    plain_fail_campaign.budget = _DummyBudget.Config()
    plain_fail_campaign.agents["a"] = _ScriptedAgent.Config(
        environment="custom",
        write_reward="0.0",
    )
    fail_res = runner.run_task(normal_task, plain_fail_campaign)
    assert fail_res.status is TrialStatus.FAILED
    assert fail_res.total_usage == {}
    assert fail_res.messages == ()

    raise_verifier_task = TaskSpec.Config(
        name="ver_raise",
        verifier=_ExplodingVerifier.Config(mode="raise"),
    ).make()
    ver_raise_res = runner.run_task(raise_verifier_task, base_campaign)
    assert ver_raise_res.status is TrialStatus.INFRA_ERROR
    assert ver_raise_res.score.reason is ScoreReason.VERIFIER_FAILED

    status_verifier_task = TaskSpec.Config(
        name="ver_status",
        verifier=_ExplodingVerifier.Config(mode="status"),
    ).make()
    ver_status_res = runner.run_task(status_verifier_task, base_campaign)
    assert ver_status_res.status is TrialStatus.INFRA_ERROR
    assert ver_status_res.score.reason is ScoreReason.VERIFIER_FAILED


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
