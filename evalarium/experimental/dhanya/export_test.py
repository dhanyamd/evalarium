from __future__ import annotations

from typing import TYPE_CHECKING

import json

from treekle import PlainTree, json_loads

import pytest

from evalarium.experimental.dhanya.contracts import FileArtifactVerifier
from evalarium.experimental.dhanya.export import (
    ChatMessage,
    ExportRecord,
    export_dpo_jsonl,
    export_rlvr_jsonl,
    export_sft_jsonl,
    record_to_chat_messages,
    split_by_task,
    transcript_to_chat_messages,
)
from evalarium.experimental.dhanya.models import (
    MessageRecord,
    Score,
    ScoreReason,
    TrialResult,
    TrialStatus,
    Validity,
)
from evalarium.experimental.dhanya.replay import SessionEvent, SessionTranscript
from evalarium.experimental.dhanya.trial import TaskSpec


if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path


def _read_jsonl(path: Path) -> list[Mapping[str, PlainTree]]:
    rows: list[Mapping[str, PlainTree]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        decoded = json_loads(line)
        assert isinstance(decoded, dict)
        rows.append(decoded)
    return rows


def _trial(
    task_name: str,
    *,
    treatment: str = "base",
    attempt: int = 0,
    passed: bool = True,
    value: float = 1.0,
    reason: ScoreReason | None = None,
    validity: Validity = Validity.VALID,
    messages: tuple[MessageRecord, ...] = (),
    artifacts: dict[str, str] | None = None,
) -> TrialResult:
    resolved_reason = reason or (ScoreReason.PASSED if passed else ScoreReason.FAILED)
    status = (
        TrialStatus.INFRA_ERROR
        if validity is Validity.INFRA_ERROR
        else (TrialStatus.PASSED if passed else TrialStatus.FAILED)
    )
    return TrialResult(
        task_name=task_name,
        treatment_name=treatment,
        attempt=attempt,
        status=status,
        validity=validity,
        score=Score(value=value, passed=passed, reason=resolved_reason),
        duration_seconds=0.1,
        messages=messages,
        artifacts=artifacts or {},
    )


def _transcript(
    session_id: str,
    prompt: str,
    assistant_reply: str,
    *,
    tool_output: str | None = None,
) -> SessionTranscript:
    events = [
        SessionEvent(kind="user", role="user", content=prompt),
        SessionEvent(
            kind="tool_call",
            role="assistant",
            content="trax list",
            tool_name="shell",
        ),
    ]
    if tool_output is not None:
        events.append(
            SessionEvent(
                kind="tool_result",
                role="tool",
                content=tool_output,
                tool_name="shell",
            ),
        )
    events.append(
        SessionEvent(kind="assistant", role="assistant", content=assistant_reply),
    )
    return SessionTranscript(
        session_id=session_id,
        source_format="sagent_jsonl",
        prompt=prompt,
        events=tuple(events),
    )


def test_chat_message_and_transcript_conversion(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Unsupported chat role"):
        ChatMessage(role="narrator", content="bad")

    msg = ChatMessage(role="tool", content="ok", name="trax")
    assert msg.as_dict() == {"role": "tool", "content": "ok", "name": "trax"}

    # Missing explicit user event falls back to inserting transcript.prompt after system.
    no_user = SessionTranscript(
        session_id="s1",
        source_format="trackinizer_json",
        prompt="Find prior failure",
        events=(
            SessionEvent(kind="assistant", role="assistant", content="   "),
            SessionEvent(kind="assistant", role="assistant", content="Exp#1 failed"),
        ),
    )
    converted = transcript_to_chat_messages(no_user, system_prompt="Be rigorous.")
    assert [m.role for m in converted] == ["system", "user", "assistant"]
    assert converted[1].content == "Find prior failure"

    # Auto-loading transcript from trial.artifacts["transcript"] and fallback to trial.messages.
    sagent_log = tmp_path / "run.jsonl"
    sagent_log.write_text(
        "\n".join(
            [
                json.dumps({"role": "user", "content": "Lower val loss"}),
                json.dumps({"role": "assistant", "content": "Switched to sin -> 0.24"}),
            ],
        )
        + "\n",
        encoding="utf-8",
    )
    from_artifact = record_to_chat_messages(
        ExportRecord(trial=_trial("osc", artifacts={"transcript": str(sagent_log)})),
    )
    assert [m.role for m in from_artifact] == ["user", "assistant"]
    assert from_artifact[1].content == "Switched to sin -> 0.24"

    from_messages = record_to_chat_messages(
        ExportRecord(
            trial=_trial(
                "osc",
                messages=(
                    MessageRecord(sender="user", recipient="agent", content="Solve it"),
                    MessageRecord(sender="tool", recipient="agent", content="val=0.22"),
                    MessageRecord(sender="coder", recipient="user", content="Done"),
                    MessageRecord(sender="coder", recipient="user", content="  "),
                ),
            ),
            system_prompt="Use trax.",
        ),
    )
    assert [m.role for m in from_messages] == ["system", "user", "tool", "assistant"]
    assert from_messages[2].name == "tool"


def test_export_sft_filters_deduplicates_and_writes_jsonl(tmp_path: Path) -> None:
    good_tr = _transcript("s1", "Improve osc", "Got 0.24", tool_output="Exp#1 failed")
    dup_tr = _transcript("s2", "Improve osc", "Got 0.24", tool_output="Exp#1 failed")
    low_tr = _transcript("s3", "Improve osc", "Got 0.45")
    empty_tr = SessionTranscript(
        session_id="s4",
        source_format="sagent_jsonl",
        prompt="Only user turn",
        events=(SessionEvent(kind="user", role="user", content="Only user turn"),),
    )

    records = [
        ExportRecord(
            trial=_trial("t1", treatment="treat_a", attempt=0, value=0.95),
            transcript=good_tr,
        ),
        ExportRecord(
            trial=_trial("t1", treatment="treat_a", attempt=1, value=0.96),
            transcript=dup_tr,
        ),
        ExportRecord(
            trial=_trial("t1", treatment="treat_b", attempt=0, value=0.99),
            transcript=good_tr,
        ),
        ExportRecord(
            trial=_trial("t2", treatment="treat_a", passed=False, value=0.2),
            transcript=low_tr,
        ),
        ExportRecord(
            trial=_trial(
                "t3",
                treatment="treat_a",
                validity=Validity.INFRA_ERROR,
                passed=False,
                value=0.0,
            ),
            transcript=good_tr,
        ),
        ExportRecord(
            trial=_trial(
                "t4",
                treatment="treat_a",
                passed=True,
                value=0.9,
                reason=ScoreReason.INVALID_OUTPUT,
            ),
            transcript=good_tr,
        ),
        ExportRecord(
            trial=_trial("t5", treatment="treat_a", passed=True, value=0.4),
            transcript=low_tr,
        ),
        ExportRecord(
            trial=_trial("t6", treatment="treat_a", passed=True, value=0.95),
            transcript=empty_tr,
        ),
    ]

    out = tmp_path / "sft.jsonl"
    summary = export_sft_jsonl(
        records,
        out,
        min_score=0.5,
        allowed_treatments=("treat_a",),
    )
    assert summary.format_name == "sft"
    assert summary.total_input == len(records)
    assert summary.exported == 1
    assert summary.skipped_by_reason == {
        "below_min_score": 1,
        "duplicate": 1,
        "empty_trajectory": 1,
        "infra_error": 1,
        "not_passed": 1,
        "treatment_filtered": 1,
        "unclean_reason": 1,
    }
    assert summary.as_dict()["schema"] == "evalarium.dhanya.export_summary.v1"

    rows = _read_jsonl(out)
    assert len(rows) == 1
    assert rows[0]["schema"] == "evalarium.dhanya.sft_example.v1"
    assert rows[0]["task_name"] == "t1"
    msgs = rows[0]["messages"]
    assert isinstance(msgs, list)
    second = msgs[1]
    assert isinstance(second, dict)
    assert isinstance(second["content"], str)
    assert second["content"].startswith("[tool_call:shell]")

    with pytest.raises(ValueError, match="finite float"):
        export_sft_jsonl(records, out, min_score=float("nan"))


def test_export_dpo_pairs_by_task_and_respects_margin_and_cap(tmp_path: Path) -> None:
    win_a = _transcript("w1", "Fix memory recall", "Queried trax and solved")
    win_b = _transcript("w2", "Fix memory recall", "Queried trax with diff path")
    fail_a = _transcript("f1", "Fix memory recall", "Repeated failed LR=0.1")
    fail_b = _transcript("f2", "Fix memory recall", "Hallucinated answer")
    empty_tr = SessionTranscript(
        session_id="e1",
        source_format="sagent_jsonl",
        prompt="No assistant reply",
        events=(SessionEvent(kind="user", role="user", content="No assistant reply"),),
    )

    records = [
        ExportRecord(
            trial=_trial("mem_1", attempt=0, passed=True, value=1.0),
            transcript=win_a,
        ),
        ExportRecord(
            trial=_trial("mem_1", attempt=1, passed=True, value=0.9),
            transcript=win_b,
        ),
        ExportRecord(
            trial=_trial("mem_1", attempt=2, passed=False, value=0.0),
            transcript=fail_a,
        ),
        ExportRecord(
            trial=_trial("mem_1", attempt=3, passed=False, value=0.2),
            transcript=fail_b,
        ),
        # Duplicate pair should be deduplicated.
        ExportRecord(
            trial=_trial("mem_1", attempt=4, passed=False, value=0.0),
            transcript=fail_a,
        ),
        # Identical transcript to win_a but lower score -> skipped (same content).
        ExportRecord(
            trial=_trial("mem_1", attempt=7, passed=False, value=0.0),
            transcript=win_a,
        ),
        # Empty trajectory (no assistant turn) -> skipped.
        ExportRecord(
            trial=_trial("mem_1", attempt=8, passed=False, value=0.0),
            transcript=empty_tr,
        ),
        # Task with only assistant messages (fallback prompt = task_name).
        ExportRecord(
            trial=_trial(
                "mem_no_user",
                attempt=0,
                passed=True,
                value=1.0,
                messages=(
                    MessageRecord(sender="coder", recipient="user", content="Win"),
                ),
            ),
        ),
        ExportRecord(
            trial=_trial(
                "mem_no_user",
                attempt=1,
                passed=False,
                value=0.0,
                messages=(
                    MessageRecord(sender="coder", recipient="user", content="Loss"),
                ),
            ),
        ),
        # Task with only failing runs -> skipped (no_chosen_candidate).
        ExportRecord(
            trial=_trial("mem_fail_only", passed=False, value=0.0),
            transcript=fail_a,
        ),
        # Task with identical passing runs -> skipped (unpaired_task).
        ExportRecord(
            trial=_trial("mem_all_win", attempt=0, passed=True, value=1.0),
            transcript=win_a,
        ),
        ExportRecord(
            trial=_trial("mem_all_win", attempt=1, passed=True, value=1.0),
            transcript=win_a,
        ),
        # Infra error and non-finite score.
        ExportRecord(
            trial=_trial(
                "mem_1",
                attempt=5,
                validity=Validity.INFRA_ERROR,
                passed=False,
                value=0.0,
            ),
            transcript=fail_a,
        ),
        ExportRecord(
            trial=_trial("mem_1", attempt=6, passed=False, value=float("nan")),
            transcript=fail_a,
        ),
    ]

    out = tmp_path / "dpo.jsonl"
    summary = export_dpo_jsonl(
        records,
        out,
        min_chosen_score=0.8,
        min_score_margin=0.5,
        max_pairs_per_task=2,
    )
    assert summary.exported == 3
    assert summary.skipped_by_reason["empty_trajectory"] == 1
    assert summary.skipped_by_reason["infra_error"] == 1
    assert summary.skipped_by_reason["non_finite_score"] == 1
    assert summary.skipped_by_reason["no_chosen_candidate"] == 1
    assert summary.skipped_by_reason["unpaired_task"] == 2

    rows = _read_jsonl(out)
    assert len(rows) == 3
    assert rows[0]["schema"] == "evalarium.dhanya.dpo_example.v1"
    assert rows[0]["prompt"] == "Fix memory recall"
    # Largest margin (1.0 - 0.0 = 1.0) comes first.
    assert rows[0]["chosen_score"] == 1.0
    assert rows[0]["rejected_score"] == 0.0
    assert rows[2]["prompt"] == "mem_no_user"

    with pytest.raises(ValueError, match="min_chosen_score"):
        export_dpo_jsonl(records, out, min_chosen_score=float("inf"))
    with pytest.raises(ValueError, match="min_score_margin"):
        export_dpo_jsonl(records, out, min_score_margin=-0.1)
    with pytest.raises(ValueError, match="max_pairs_per_task"):
        export_dpo_jsonl(records, out, max_pairs_per_task=0)


def test_split_by_task_prevents_leakage_and_is_deterministic() -> None:
    records = [
        ExportRecord(trial=_trial(f"task_{idx}", attempt=attempt))
        for idx in range(5)
        for attempt in range(3)
    ]
    train_a, eval_a = split_by_task(records, eval_fraction=0.4, salt="seed1")
    train_b, eval_b = split_by_task(records, eval_fraction=0.4, salt="seed1")
    assert train_a == train_b
    assert eval_a == eval_b

    train_tasks = {r.trial.task_name for r in train_a}
    eval_tasks = {r.trial.task_name for r in eval_a}
    assert train_tasks.isdisjoint(eval_tasks)
    assert len(eval_tasks) == 2
    assert len(train_tasks) == 3

    assert split_by_task([], eval_fraction=0.2) == ((), ())
    all_train, no_eval = split_by_task(records, eval_fraction=0.0)
    assert len(all_train) == len(records)
    assert no_eval == ()
    no_train, all_eval = split_by_task(records, eval_fraction=1.0)
    assert no_train == ()
    assert len(all_eval) == len(records)

    with pytest.raises(ValueError, match="eval_fraction"):
        split_by_task(records, eval_fraction=1.5)


def test_export_rlvr_jsonl_manifest(tmp_path: Path) -> None:
    prompt_file = tmp_path / "osc.md"
    prompt_file.write_text("Beat oscillator baseline below 0.30.", encoding="utf-8")
    verifier_cfg = FileArtifactVerifier.Config(filename="result.json")

    t1 = TaskSpec(
        TaskSpec.Config(
            name="osc_1",
            prompt=prompt_file,
            skills={"trax": "Use trax list first."},
            verifier=verifier_cfg,
        ),
    )
    t1_dup = TaskSpec(
        TaskSpec.Config(name="osc_1", prompt="dup", verifier=verifier_cfg),
    )
    t_empty = TaskSpec(
        TaskSpec.Config(name="empty_prompt", prompt="   ", verifier=verifier_cfg),
    )
    t_missing_path = TaskSpec(
        TaskSpec.Config(
            name="missing_path_prompt",
            prompt=tmp_path / "nonexistent.md",
            verifier=verifier_cfg,
        ),
    )

    out = tmp_path / "rlvr.jsonl"
    summary = export_rlvr_jsonl(
        [t1, t1_dup, t_empty, t_missing_path],
        out,
        split="audit",
        system_prompt="Follow scientific controls.",
    )
    assert summary.format_name == "rlvr"
    assert summary.exported == 2
    assert summary.skipped_by_reason == {"duplicate": 1, "empty_prompt": 1}

    rows = _read_jsonl(out)
    assert len(rows) == 2
    assert rows[0]["schema"] == "evalarium.dhanya.rlvr_record.v1"
    assert rows[0]["task_name"] == "osc_1"
    assert rows[0]["split"] == "audit"
    assert rows[0]["prompt"] == "Beat oscillator baseline below 0.30."
    skill_digests = rows[0]["skill_digests"]
    assert isinstance(skill_digests, dict)
    assert "trax" in skill_digests
    verifier_type = rows[0]["verifier_type"]
    assert isinstance(verifier_type, str)
    assert verifier_type.endswith("FileArtifactVerifier")
    assert rows[1]["task_name"] == "missing_path_prompt"

    with pytest.raises(ValueError, match="split"):
        export_rlvr_jsonl([t1], out, split="   ")


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
