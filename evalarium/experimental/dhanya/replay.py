"""Session-to-eval extraction (Sagent/KnowOp JSONL + Trackinizer JSON) and regrading."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import math
import time

from treekle import PlainTree, from_plain, json_loads, to_plain

from evalarium.experimental.dhanya.models import (
    Score,
    ScoreReason,
    TrialResult,
    TrialStatus,
    Validity,
    append_trial_receipt,
)
from evalarium.experimental.dhanya.trial import TaskSpec


if TYPE_CHECKING:
    from pathlib import Path

    from configgle import Makeable

    from evalarium.experimental.dhanya.contracts import Verifier, WorkspaceSetup


__all__ = [
    "SessionEvent",
    "SessionTranscript",
    "load_sagent_jsonl",
    "load_session",
    "load_trackinizer_json",
    "regrade_trial_result",
    "regrade_workspace",
    "session_to_task_spec",
]


@dataclass(frozen=True, slots=True, kw_only=True)
class SessionEvent:
    """One normalized message, tool event, or issue note extracted from a session."""

    kind: str
    role: str
    content: str
    tool_name: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class SessionTranscript:
    """Normalized representation of a stored Sagent, KnowOp, or Trackinizer session."""

    session_id: str
    source_format: str
    prompt: str
    events: tuple[SessionEvent, ...] = ()
    metadata: Mapping[str, PlainTree] = field(default_factory=dict[str, PlainTree])

    def as_dict(self) -> dict[str, PlainTree]:
        """Serialize this normalized transcript to a JSON-safe Treekle dictionary."""
        payload = from_plain(to_plain(self, target=type(self)), dict[str, PlainTree])
        return {"schema": "evalarium.dhanya.session_transcript.v1", **payload}


def load_sagent_jsonl(path: Path) -> SessionTranscript:
    """Parse a stored Sagent or KnowOp ``.jsonl`` session journal.

    Args:
        path: Path to an existing ``.jsonl`` session log.

    Returns:
        transcript: Normalized ``SessionTranscript`` with extracted prompt and events.

    """
    if not path.is_file():
        raise FileNotFoundError(f"Session JSONL not found: {path}")
    events: list[SessionEvent] = []
    text = path.read_bytes().decode(
        "utf-8",  # pragma: no mutate[case-insensitive] -- Codec names ignore case.
    )
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue
        decoded = json_loads(stripped)
        if not isinstance(decoded, dict):
            raise TypeError(
                "Each JSONL session line must decode to a JSON object.",  # pragma: no mutate[diagnostic-text] -- Human-readable error text.
            )
        event = _parse_sagent_record(decoded)
        if event is not None and event.content.strip():
            events.append(event)
    prompt = next(
        (ev.content for ev in events if ev.kind == "user"),
        events[0].content if events else "",
    )
    if not prompt.strip():
        raise ValueError(f"No prompt or message events found in {path}")
    return SessionTranscript(
        session_id=path.stem,
        source_format="sagent_jsonl",
        prompt=prompt,
        events=tuple(events),
        metadata={"source_path": str(path)},
    )


def load_trackinizer_json(path: Path) -> SessionTranscript:
    """Parse a Trackinizer JSON export (``trax ... --format json`` or REST payload).

    Args:
        path: Path to an existing Trackinizer ``.json`` export file.

    Returns:
        transcript: Normalized ``SessionTranscript`` built from issue fields.

    """
    if not path.is_file():
        raise FileNotFoundError(f"Trackinizer JSON not found: {path}")
    raw_text = path.read_bytes().decode(
        "utf-8",  # pragma: no mutate[case-insensitive] -- Codec names ignore case.
    )
    decoded = json_loads(raw_text)
    if not isinstance(decoded, dict):
        raise TypeError(
            "Trackinizer JSON export must decode to a JSON object.",  # pragma: no mutate[diagnostic-text] -- Human-readable error text.
        )
    raw_node = decoded.get("record")
    if not isinstance(raw_node, dict):
        raw_node = decoded.get("self")
    node = raw_node if isinstance(raw_node, dict) else decoded
    title = _string_field(node, "title")
    description = _string_field(node, "description")
    validation = _string_field(node, "validation")
    seq = node.get("seq")
    session_id = f"issue_{seq}" if isinstance(seq, int) else path.stem

    parts = [part for part in (title, description, validation) if part.strip()]
    if not parts:
        raise ValueError(f"No title, description, or validation text found in {path}")

    events: list[SessionEvent] = []
    if title:
        events.append(SessionEvent(kind="issue", role="user", content=title))
    if description:
        events.append(
            SessionEvent(kind="description", role="user", content=description),
        )
    if validation:
        events.append(
            SessionEvent(kind="validation", role="system", content=validation),
        )

    return SessionTranscript(
        session_id=session_id,
        source_format="trackinizer_json",
        prompt="\n\n".join(parts),
        events=tuple(events),
        metadata={"source_path": str(path), "title": title},
    )


def load_session(path: Path) -> SessionTranscript:
    """Load a stored Sagent/KnowOp ``.jsonl`` or Trackinizer ``.json`` session.

    Args:
        path: Path ending in ``.jsonl`` or ``.json``.

    Returns:
        transcript: Normalized ``SessionTranscript`` parsed from ``path``.

    """
    suffix = path.suffix.lower()
    if suffix == ".jsonl":
        return load_sagent_jsonl(path)
    if suffix == ".json":
        return load_trackinizer_json(path)
    raise ValueError(
        f"Unsupported session file extension {suffix!r}; expected '.jsonl' or '.json'.",
    )


def session_to_task_spec(
    transcript: SessionTranscript,
    *,
    verifier: Makeable[Verifier],
    name: str | None = None,
    setup: Makeable[WorkspaceSetup] | None = None,
    skills: Mapping[str, Path | str] | None = None,
    extra_instructions: str = "",
) -> TaskSpec:
    """Convert a stored ``SessionTranscript`` into a runnable ``TaskSpec``.

    Args:
        transcript: Loaded session transcript providing the base task prompt.
        verifier: Makeable verifier config used to score candidate runs.
        name: Optional override for the resulting task name.
        setup: Optional fixture seeder for the isolated working directory.
        skills: Optional skills registered onto the resulting task.
        extra_instructions: Optional addendum appended to ``transcript.prompt``.

    Returns:
        task: Runnable ``TaskSpec`` constructed from ``transcript``.

    """
    task_name = (name or transcript.session_id).strip()
    prompt = (
        f"{transcript.prompt}\n\n{extra_instructions.strip()}"
        if extra_instructions.strip()
        else transcript.prompt
    )
    return TaskSpec.Config(
        name=task_name,
        prompt=prompt,
        setup=setup,
        skills=dict(skills) if skills is not None else {},
        verifier=verifier,
    ).make()


def regrade_workspace(
    *,
    task_name: str,
    treatment_name: str,
    working_dir: Path,
    artifact_dir: Path,
    verifier: Verifier,
    attempt: int = 0,
    base_result: TrialResult | None = None,
    receipt_path: Path | None = None,
) -> TrialResult:
    """Re-run ``verifier`` against a recorded workspace without invoking any agent.

    Args:
        task_name: Identifier of the evaluated task.
        treatment_name: Arm identifier recorded in the regraded receipt.
        working_dir: Saved workspace directory produced by the earlier run.
        artifact_dir: Saved artifact directory inspected by ``verifier``.
        verifier: Updated verifier instance to run against the saved outputs.
        attempt: Attempt index associated with the trial.
        base_result: Optional earlier ``TrialResult`` whose usage/hashes are kept.
        receipt_path: Optional JSONL file where the regraded receipt is appended.

    Returns:
        result: Newly scored ``TrialResult`` preserving original telemetry when given.

    """
    started = time.perf_counter()
    try:
        score = verifier.verify(working_dir=working_dir, artifact_dir=artifact_dir)
    except Exception as exc:  # noqa: BLE001 -- Verifier crashes must remain infra errors.
        score = Score(
            value=math.nan,
            passed=False,
            reason=ScoreReason.VERIFIER_FAILED,
            details={"error": f"{type(exc).__name__}: {exc}"},
        )

    if score.reason is ScoreReason.VERIFIER_FAILED:
        status = TrialStatus.INFRA_ERROR
        validity = Validity.INFRA_ERROR
        failure_reason: str | None = "verifier_failed"
    elif score.passed:
        status = TrialStatus.PASSED
        validity = Validity.VALID
        failure_reason = None
    else:
        status = TrialStatus.FAILED
        validity = Validity.VALID
        failure_reason = str(score.reason)

    artifacts = {
        path.relative_to(artifact_dir).as_posix(): str(path)
        for path in sorted(artifact_dir.rglob("*"))
        if path.is_file()
    }
    result = TrialResult(
        task_name=task_name,
        treatment_name=treatment_name,
        attempt=attempt,
        status=status,
        validity=validity,
        score=score,
        duration_seconds=time.perf_counter() - started,
        usage_by_agent=base_result.usage_by_agent if base_result is not None else {},
        total_usage=base_result.total_usage if base_result is not None else {},
        messages=base_result.messages if base_result is not None else (),
        skill_digests=base_result.skill_digests if base_result is not None else {},
        prompt_digest=base_result.prompt_digest if base_result is not None else None,
        artifacts=artifacts,
        failure_reason=failure_reason,
    )
    if receipt_path is not None:
        append_trial_receipt(receipt_path, result)
    return result


def regrade_trial_result(
    result: TrialResult,
    *,
    working_dir: Path,
    artifact_dir: Path,
    verifier: Verifier,
    receipt_path: Path | None = None,
) -> TrialResult:
    """Regrade a previously recorded ``TrialResult`` under an updated verifier.

    Args:
        result: Earlier ``TrialResult`` supplying identity, usage, and digests.
        working_dir: Saved workspace directory to re-verify.
        artifact_dir: Saved artifact directory to re-verify.
        verifier: Updated verifier instance to run.
        receipt_path: Optional JSONL file where the regraded receipt is appended.

    Returns:
        regraded: Fresh ``TrialResult`` scored by ``verifier``.

    """
    return regrade_workspace(
        task_name=result.task_name,
        treatment_name=result.treatment_name,
        working_dir=working_dir,
        artifact_dir=artifact_dir,
        verifier=verifier,
        attempt=result.attempt,
        base_result=result,
        receipt_path=receipt_path,
    )


def _string_field(mapping: Mapping[str, PlainTree], key: str) -> str:
    value = mapping.get(key)
    return value if isinstance(value, str) else ""


def _parse_sagent_record(raw: Mapping[str, PlainTree]) -> SessionEvent | None:
    obj_type = _string_field(raw, "py/object")
    if obj_type == "UserMessage":
        return SessionEvent(
            kind="user",
            role="user",
            content=_string_field(raw, "content"),
        )
    if obj_type == "AssistantMessage":
        return SessionEvent(
            kind="assistant",
            role="assistant",
            content=_string_field(raw, "content"),
        )
    if obj_type == "ToolCall":
        name = _string_field(raw, "name") or "tool"
        args = raw.get("arguments")
        return SessionEvent(
            kind="tool_call",
            role="assistant",
            content=str(args) if args is not None else "",
            tool_name=name,
        )
    if obj_type == "ToolMessage":
        stdout = raw.get("stdout")
        if isinstance(stdout, list):
            text = "".join(item for item in stdout if isinstance(item, str))
        else:
            text = _string_field(raw, "shown")
        return SessionEvent(kind="tool_result", role="tool", content=text)
    role = _string_field(raw, "role")
    content = _string_field(raw, "content")
    if role and content:
        return SessionEvent(kind=role, role=role, content=content)
    return None
