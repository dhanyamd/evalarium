"""Training-data exporters turning audited eval trials into SFT, DPO, and RLVR JSONL."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

import hashlib
import json
import math

from treekle import PlainTree

from evalarium.experimental.dhanya.models import (
    ScoreReason,
    TrialResult,
    sha256_resource,
    sha256_text,
)
from evalarium.experimental.dhanya.replay import (
    SessionEvent,
    SessionTranscript,
    load_session,
)


if TYPE_CHECKING:
    from evalarium.experimental.dhanya.trial import TaskSpec


__all__ = [
    "ChatMessage",
    "DPOExample",
    "ExportRecord",
    "ExportSummary",
    "RLVRRecord",
    "SFTExample",
    "export_dpo_jsonl",
    "export_rlvr_jsonl",
    "export_sft_jsonl",
    "record_to_chat_messages",
    "split_by_task",
    "transcript_to_chat_messages",
]


@dataclass(frozen=True, slots=True, kw_only=True)
class ChatMessage:
    """One OpenAI/Qwen-compatible chat turn."""

    role: str
    content: str
    name: str | None = None

    def __post_init__(self) -> None:
        if self.role not in {"system", "user", "assistant", "tool"}:
            raise ValueError(f"Unsupported chat role: {self.role!r}")

    def as_dict(self) -> dict[str, PlainTree]:
        """Serialize this chat message to a JSON-safe dictionary.

        Returns:
            payload: Dictionary containing ``role``, ``content``, and optional ``name``.

        """
        out: dict[str, PlainTree] = {"role": self.role, "content": self.content}
        if self.name is not None:
            out["name"] = self.name
        return out


@dataclass(frozen=True, slots=True, kw_only=True)
class ExportRecord:
    """One graded trial bundled with its optional session transcript for dataset export."""

    trial: TrialResult
    transcript: SessionTranscript | None = None
    system_prompt: str = ""


@dataclass(frozen=True, slots=True, kw_only=True)
class SFTExample:
    """One verified chat trajectory ready for supervised fine-tuning."""

    task_name: str
    treatment_name: str
    attempt: int
    score_value: float
    messages: tuple[ChatMessage, ...]
    metadata: Mapping[str, PlainTree] = field(default_factory=dict[str, PlainTree])

    def as_dict(self) -> dict[str, PlainTree]:
        """Serialize this SFT example into standard chat-JSONL form.

        Returns:
            payload: JSON-safe SFT record dictionary.

        """
        return {
            "schema": "evalarium.dhanya.sft_example.v1",
            "task_name": self.task_name,
            "treatment_name": self.treatment_name,
            "attempt": self.attempt,
            "score_value": self.score_value,
            "messages": [msg.as_dict() for msg in self.messages],
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True, slots=True, kw_only=True)
class DPOExample:
    """One same-task preference pair contrasting a verified pass against a weaker/failed run."""

    task_name: str
    prompt: str
    chosen: tuple[ChatMessage, ...]
    rejected: tuple[ChatMessage, ...]
    chosen_score: float
    rejected_score: float
    metadata: Mapping[str, PlainTree] = field(default_factory=dict[str, PlainTree])

    def as_dict(self) -> dict[str, PlainTree]:
        """Serialize this preference pair into standard DPO-JSONL form.

        Returns:
            payload: JSON-safe DPO record dictionary.

        """
        return {
            "schema": "evalarium.dhanya.dpo_example.v1",
            "task_name": self.task_name,
            "prompt": self.prompt,
            "chosen": [msg.as_dict() for msg in self.chosen],
            "rejected": [msg.as_dict() for msg in self.rejected],
            "chosen_score": self.chosen_score,
            "rejected_score": self.rejected_score,
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True, slots=True, kw_only=True)
class RLVRRecord:
    """One verifiable RL task entry pointing at its prompt, skills, and verifier class."""

    task_name: str
    split: str
    prompt: str
    system_prompt: str
    prompt_digest: str
    skill_digests: Mapping[str, str]
    verifier_type: str
    metadata: Mapping[str, PlainTree] = field(default_factory=dict[str, PlainTree])

    def as_dict(self) -> dict[str, PlainTree]:
        """Serialize this RLVR manifest record into JSON-safe form.

        Returns:
            payload: JSON-safe RLVR manifest dictionary.

        """
        return {
            "schema": "evalarium.dhanya.rlvr_record.v1",
            "task_name": self.task_name,
            "split": self.split,
            "prompt": self.prompt,
            "system_prompt": self.system_prompt,
            "prompt_digest": self.prompt_digest,
            "skill_digests": dict(self.skill_digests),
            "verifier_type": self.verifier_type,
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True, slots=True, kw_only=True)
class ExportSummary:
    """Audit summary returned after writing a JSONL training dataset."""

    format_name: str
    total_input: int
    exported: int
    skipped_by_reason: Mapping[str, int]
    content_digest: str

    def as_dict(self) -> dict[str, PlainTree]:
        """Serialize this summary into a JSON-safe dictionary.

        Returns:
            payload: JSON-safe export summary dictionary.

        """
        return {
            "schema": "evalarium.dhanya.export_summary.v1",
            "format_name": self.format_name,
            "total_input": self.total_input,
            "exported": self.exported,
            "skipped_by_reason": dict(self.skipped_by_reason),
            "content_digest": self.content_digest,
        }


def transcript_to_chat_messages(
    transcript: SessionTranscript,
    *,
    system_prompt: str = "",
) -> tuple[ChatMessage, ...]:
    """Convert a normalized ``SessionTranscript`` into OpenAI/Qwen chat turns.

    Args:
        transcript: Parsed Sagent, KnowOp, or Trackinizer transcript.
        system_prompt: Optional leading system instruction prepended when non-empty.

    Returns:
        messages: Ordered tuple of normalized ``ChatMessage`` turns.

    """
    messages: list[ChatMessage] = []
    if system_prompt.strip():
        messages.append(ChatMessage(role="system", content=system_prompt.strip()))

    saw_user = False
    for event in transcript.events:
        content = event.content.strip()
        if not content:
            continue
        role = _normalize_event_role(event)
        if role == "user":
            saw_user = True
        tool_name = event.tool_name
        has_tool_name = tool_name is not None and bool(tool_name)
        name = tool_name if role == "tool" and has_tool_name else None
        if event.kind.strip().lower() == "tool_call" and has_tool_name:
            content = f"[tool_call:{tool_name}] {content}"
        messages.append(ChatMessage(role=role, content=content, name=name))

    if not saw_user and transcript.prompt.strip():
        insert_at = 1 if (messages and messages[0].role == "system") else 0
        messages.insert(
            insert_at,
            ChatMessage(role="user", content=transcript.prompt.strip()),
        )
    return tuple(messages)


def record_to_chat_messages(record: ExportRecord) -> tuple[ChatMessage, ...]:
    """Extract normalized chat messages from an ``ExportRecord``.

    Resolves the transcript from ``record.transcript`` first, then from
    ``record.trial.artifacts["transcript"]`` if it points to an existing file,
    and finally falls back to ``record.trial.messages``.

    Args:
        record: Graded trial bundled with an optional session transcript.

    Returns:
        messages: Ordered tuple of normalized ``ChatMessage`` turns.

    """
    transcript = record.transcript
    if transcript is None:
        artifact_path = record.trial.artifacts.get("transcript")
        if artifact_path is not None and bool(artifact_path):
            candidate = Path(artifact_path)
            if candidate.is_file():
                transcript = load_session(candidate)
    if transcript is not None:
        return transcript_to_chat_messages(
            transcript,
            system_prompt=record.system_prompt,
        )

    messages: list[ChatMessage] = []
    if record.system_prompt.strip():
        messages.append(
            ChatMessage(role="system", content=record.system_prompt.strip()),
        )
    for msg in record.trial.messages:
        content = msg.content.strip()
        if not content:
            continue
        role = _resolve_role(msg.sender)
        name = msg.sender if role == "tool" else None
        messages.append(ChatMessage(role=role, content=content, name=name))
    return tuple(messages)


def split_by_task(
    records: Sequence[ExportRecord],
    *,
    eval_fraction: float = 0.2,
    salt: str = "evalarium.export.v1",
) -> tuple[tuple[ExportRecord, ...], tuple[ExportRecord, ...]]:
    """Deterministically partition records into ``(train, eval)`` grouped strictly by task.

    All attempts belonging to the same ``task_name`` always land in the same split,
    preventing train/eval task leakage.

    Args:
        records: Input graded trial records.
        eval_fraction: Target fraction of unique tasks routed to ``eval`` in ``[0.0, 1.0]``.
        salt: Deterministic hash salt controlling bucket assignment.

    Returns:
        splits: Tuple of ``(train_records, eval_records)``.

    """
    if not math.isfinite(eval_fraction) or eval_fraction < 0.0 or eval_fraction > 1.0:
        raise ValueError("eval_fraction must be a finite float in [0.0, 1.0].")
    if not records:
        return (), ()

    unique_tasks = sorted({rec.trial.task_name for rec in records})
    if eval_fraction == 0.0:
        eval_tasks: set[str] = set()
    elif eval_fraction == 1.0:
        eval_tasks = set(unique_tasks)
    else:
        ordered = sorted(
            unique_tasks,
            key=lambda task: hashlib.sha256(f"{salt}:{task}".encode()).hexdigest(),
        )
        eval_count = round(len(ordered) * eval_fraction)
        if len(ordered) >= 2:
            eval_count = max(1, min(len(ordered) - 1, eval_count))
        eval_tasks = set(ordered[:eval_count])

    train = tuple(rec for rec in records if rec.trial.task_name not in eval_tasks)
    held_out = tuple(rec for rec in records if rec.trial.task_name in eval_tasks)
    return train, held_out


def export_sft_jsonl(
    records: Sequence[ExportRecord],
    output_path: Path,
    *,
    min_score: float = 0.0,
    require_passed: bool = True,
    require_clean_reason: bool = True,
    allowed_treatments: Sequence[str] | None = None,
    deduplicate: bool = True,
) -> ExportSummary:
    """Export verified passing trajectories to OpenAI/Qwen chat-SFT JSONL.

    Args:
        records: Graded trials with optional transcripts.
        output_path: Destination ``.jsonl`` file path.
        min_score: Minimum finite ``trial.score.value`` required for inclusion.
        require_passed: When ``True``, drop trials whose verifier returned ``passed=False``.
        require_clean_reason: When ``True``, require ``score.reason is ScoreReason.PASSED``.
        allowed_treatments: Optional whitelist of treatment names to include.
        deduplicate: When ``True``, drop identical ``(task_name, messages)`` duplicates.

    Returns:
        summary: Counts of exported and skipped records plus the output SHA-256 digest.

    """
    if not math.isfinite(min_score):
        raise ValueError("min_score must be a finite float.")
    allowed_set = set(allowed_treatments) if allowed_treatments is not None else None
    skipped: dict[str, int] = defaultdict(int)
    seen_keys: set[tuple[str, str]] = set()
    rows: list[dict[str, PlainTree]] = []

    for record in records:
        trial = record.trial
        if not trial.counted:
            skipped["infra_error"] += 1
            continue
        if allowed_set is not None and trial.treatment_name not in allowed_set:
            skipped["treatment_filtered"] += 1
            continue
        if require_passed and not trial.score.passed:
            skipped["not_passed"] += 1
            continue
        if require_clean_reason and trial.score.reason is not ScoreReason.PASSED:
            skipped["unclean_reason"] += 1
            continue
        if not math.isfinite(trial.score.value) or trial.score.value < min_score:
            skipped["below_min_score"] += 1
            continue

        messages = record_to_chat_messages(record)
        if not _has_assistant_turn(messages):
            skipped["empty_trajectory"] += 1
            continue

        dedup_key = (trial.task_name, _messages_digest(messages))
        if deduplicate and dedup_key in seen_keys:
            skipped["duplicate"] += 1
            continue
        seen_keys.add(dedup_key)

        example = SFTExample(
            task_name=trial.task_name,
            treatment_name=trial.treatment_name,
            attempt=trial.attempt,
            score_value=trial.score.value,
            messages=messages,
            metadata={
                "reason": trial.score.reason.value,
                "prompt_digest": trial.prompt_digest or "",
                "skill_digests": dict(trial.skill_digests),
                "duration_seconds": trial.duration_seconds,
            },
        )
        rows.append(example.as_dict())

    digest = _write_jsonl(output_path, rows)
    return ExportSummary(
        format_name="sft",
        total_input=len(records),
        exported=len(rows),
        skipped_by_reason=dict(sorted(skipped.items())),
        content_digest=digest,
    )


def export_dpo_jsonl(
    records: Sequence[ExportRecord],
    output_path: Path,
    *,
    min_chosen_score: float = 0.5,
    min_score_margin: float = 0.1,
    require_chosen_passed: bool = True,
    max_pairs_per_task: int = 4,
    deduplicate: bool = True,
) -> ExportSummary:
    """Export same-task ``(chosen, rejected)`` preference pairs to DPO JSONL.

    Args:
        records: Graded trials across one or more tasks.
        output_path: Destination ``.jsonl`` file path.
        min_chosen_score: Minimum finite score for a ``chosen`` trajectory.
        min_score_margin: Minimum positive ``chosen_score - rejected_score`` margin.
        require_chosen_passed: When ``True``, require ``chosen.trial.score.passed``.
        max_pairs_per_task: Maximum number of pairs emitted per unique ``task_name``.
        deduplicate: When ``True``, drop identical ``(task, chosen_digest, rejected_digest)`` pairs.

    Returns:
        summary: Counts of exported pairs, skipped records, and the output SHA-256 digest.

    """
    if not math.isfinite(min_chosen_score):
        raise ValueError("min_chosen_score must be a finite float.")
    if not math.isfinite(min_score_margin) or min_score_margin < 0.0:
        raise ValueError("min_score_margin must be a finite non-negative float.")
    if max_pairs_per_task < 1:
        raise ValueError("max_pairs_per_task must be at least 1.")

    skipped: dict[str, int] = defaultdict(int)
    by_task: dict[str, list[tuple[ExportRecord, tuple[ChatMessage, ...], str]]] = (
        defaultdict(
            list,
        )
    )

    for record in records:
        trial = record.trial
        if not trial.counted:
            skipped["infra_error"] += 1
            continue
        if not math.isfinite(trial.score.value):
            skipped["non_finite_score"] += 1
            continue
        messages = record_to_chat_messages(record)
        if not _has_assistant_turn(messages):
            skipped["empty_trajectory"] += 1
            continue
        by_task[trial.task_name].append((record, messages, _messages_digest(messages)))

    rows: list[dict[str, PlainTree]] = []
    seen_pairs: set[tuple[str, str, str]] = set()

    for task_name in sorted(by_task):
        entries = by_task[task_name]
        chosen_pool = [
            entry
            for entry in entries
            if entry[0].trial.score.value >= min_chosen_score
            and (not require_chosen_passed or entry[0].trial.score.passed)
        ]
        if not chosen_pool:
            skipped["no_chosen_candidate"] += len(entries)
            continue

        candidate_pairs: list[
            tuple[
                float,
                tuple[ExportRecord, tuple[ChatMessage, ...], str],
                tuple[ExportRecord, tuple[ChatMessage, ...], str],
            ]
        ] = []
        for chosen_entry in chosen_pool:
            c_trial = chosen_entry[0].trial
            for rej_entry in entries:
                r_trial = rej_entry[0].trial
                margin = c_trial.score.value - r_trial.score.value
                is_worse = (not r_trial.score.passed and c_trial.score.passed) or (
                    margin >= min_score_margin and margin > 0.0
                )
                if not is_worse or margin < min_score_margin:
                    continue
                if chosen_entry[2] == rej_entry[2]:
                    continue
                candidate_pairs.append((margin, chosen_entry, rej_entry))

        if not candidate_pairs:
            skipped["unpaired_task"] += len(entries)
            continue

        candidate_pairs.sort(
            key=lambda item: (
                -item[0],
                -item[1][0].trial.score.value,
                item[2][0].trial.score.value,
                item[1][0].trial.treatment_name,
                item[1][0].trial.attempt,
                item[2][0].trial.treatment_name,
                item[2][0].trial.attempt,
            ),
        )

        emitted = 0
        for margin, chosen_entry, rej_entry in candidate_pairs:
            if emitted >= max_pairs_per_task:
                break
            pair_key = (task_name, chosen_entry[2], rej_entry[2])
            if deduplicate and pair_key in seen_pairs:
                skipped["duplicate"] += 1
                continue
            seen_pairs.add(pair_key)

            c_rec, c_msgs, _ = chosen_entry
            r_rec, r_msgs, _ = rej_entry
            prompt = _extract_prompt_text(c_msgs, fallback=task_name)
            example = DPOExample(
                task_name=task_name,
                prompt=prompt,
                chosen=c_msgs,
                rejected=r_msgs,
                chosen_score=c_rec.trial.score.value,
                rejected_score=r_rec.trial.score.value,
                metadata={
                    "score_margin": margin,
                    "chosen_treatment": c_rec.trial.treatment_name,
                    "rejected_treatment": r_rec.trial.treatment_name,
                    "chosen_attempt": c_rec.trial.attempt,
                    "rejected_attempt": r_rec.trial.attempt,
                    "rejected_reason": r_rec.trial.score.reason.value,
                },
            )
            rows.append(example.as_dict())
            emitted += 1

    digest = _write_jsonl(output_path, rows)
    return ExportSummary(
        format_name="dpo",
        total_input=len(records),
        exported=len(rows),
        skipped_by_reason=dict(sorted(skipped.items())),
        content_digest=digest,
    )


def export_rlvr_jsonl(
    tasks: Sequence[TaskSpec],
    output_path: Path,
    *,
    split: str = "train",
    system_prompt: str = "",
) -> ExportSummary:
    """Export ``TaskSpec`` definitions as an RLVR / GRPO verifiable-task manifest JSONL.

    Args:
        tasks: Evaluation tasks with attached verifiers.
        output_path: Destination ``.jsonl`` file path.
        split: Dataset partition tag (for example ``"train"``, ``"val"``, or ``"audit"``).
        system_prompt: Optional shared system instruction attached to each entry.

    Returns:
        summary: Export summary with record counts and manifest SHA-256 digest.

    """
    if not split.strip():
        raise ValueError("split must not be empty.")
    skipped: dict[str, int] = defaultdict(int)
    seen_names: set[str] = set()
    rows: list[dict[str, PlainTree]] = []

    for task in tasks:
        if task.name in seen_names:
            skipped["duplicate"] += 1
            continue
        seen_names.add(task.name)
        prompt_text = _resolve_prompt_text(task.prompt).strip()
        if not prompt_text:
            skipped["empty_prompt"] += 1
            continue

        skill_digests = {
            name: sha256_resource(resource)
            for name, resource in sorted(task.skills.items())
        }
        verifier_cls = type(task.verifier)
        verifier_type = f"{verifier_cls.__module__}.{verifier_cls.__qualname__}"
        record = RLVRRecord(
            task_name=task.name,
            split=split.strip(),
            prompt=prompt_text,
            system_prompt=system_prompt.strip(),
            prompt_digest=sha256_text(prompt_text),
            skill_digests=skill_digests,
            verifier_type=verifier_type,
            metadata={"has_setup": task.setup is not None},
        )
        rows.append(record.as_dict())

    digest = _write_jsonl(output_path, rows)
    return ExportSummary(
        format_name="rlvr",
        total_input=len(tasks),
        exported=len(rows),
        skipped_by_reason=dict(sorted(skipped.items())),
        content_digest=digest,
    )


def _resolve_role(raw: str) -> str:
    aliases = {
        "system": "system",
        "user": "user",
        "human": "user",
        "assistant": "assistant",
        "model": "assistant",
        "agent": "assistant",
        "tool": "tool",
        "tool_result": "tool",
        "function": "tool",
    }
    return aliases.get(raw.strip().lower(), "assistant")


def _normalize_event_role(event: SessionEvent) -> str:
    kind_key = event.kind.strip().lower()
    if kind_key in {"tool_result", "tool"}:
        return "tool"
    if kind_key == "tool_call":
        return "assistant"
    return _resolve_role(event.role)


def _has_assistant_turn(messages: Sequence[ChatMessage]) -> bool:
    return any(msg.role == "assistant" and msg.content.strip() for msg in messages)


def _messages_digest(messages: Sequence[ChatMessage]) -> str:
    encoded = json.dumps([m.as_dict() for m in messages], sort_keys=True)
    return sha256_text(encoded)


def _extract_prompt_text(messages: Sequence[ChatMessage], fallback: str) -> str:
    for msg in messages:
        if msg.role == "user" and msg.content.strip():
            return msg.content.strip()
    return fallback


def _write_jsonl(path: Path, rows: Sequence[Mapping[str, PlainTree]]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(dict(row), sort_keys=True) for row in rows]
    payload = ("\n".join(lines) + "\n") if lines else ""
    path.write_text(payload, encoding="utf-8")
    return sha256_text(payload)


def _resolve_prompt_text(prompt: Path | str) -> str:
    if isinstance(prompt, Path):
        if prompt.is_file():
            return prompt.read_text(encoding="utf-8")
        return str(prompt)
    return prompt
