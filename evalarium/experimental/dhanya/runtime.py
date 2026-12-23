"""Local implementations of community campaign environment, budget, and switchboard."""

from __future__ import annotations

from collections import defaultdict
from contextvars import ContextVar
from dataclasses import field
from pathlib import Path
from typing import TYPE_CHECKING

import asyncio
import math
import subprocess
import time

from configgle import Fig, Makes
from httpx import Client, MockTransport, Request, Response

from evalarium.experimental.community.types import AgentConfig
from evalarium.experimental.dhanya.models import MessageRecord


if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from evalarium.experimental.community.types import AgentResources, Shell


__all__ = [
    "CommandAgent",
    "LocalEnvironment",
    "MessageBus",
    "ResourceBudget",
    "SubprocessShell",
    "render_agent_prompt",
]

_ACTIVE_BUDGET_SINK: ContextVar[list[ResourceBudget] | None] = ContextVar(
    "_ACTIVE_BUDGET_SINK",
    default=None,
)
_ACTIVE_BUS_SINK: ContextVar[list[MessageBus] | None] = ContextVar(
    "_ACTIVE_BUS_SINK",
    default=None,
)


class SubprocessShell:
    """Runs commands locally inside a lazily resolved working directory."""

    def __init__(
        self,
        get_cwd: Path | str | None = None,
        *,
        cwd_provider: object | None = None,
        timeout_seconds: float = 30.0,
        env: Mapping[str, str] | None = None,
    ) -> None:
        self._fixed_cwd = Path(get_cwd) if get_cwd is not None else None
        self._cwd_provider = cwd_provider
        self._timeout_seconds = timeout_seconds
        self._env = dict(env) if env is not None else None

    def _resolve_cwd(self) -> Path:
        if isinstance(self._cwd_provider, LocalEnvironment):
            raw = self._cwd_provider.working_dir
            cwd = Path(raw)
        elif self._fixed_cwd is not None:
            cwd = self._fixed_cwd
        else:
            cwd = Path.cwd()
        cwd.mkdir(parents=True, exist_ok=True)
        return cwd

    def run(self, args: Sequence[str]) -> subprocess.CompletedProcess[str]:
        """Execute ``args`` via ``subprocess.run`` inside the sandbox directory.

        Args:
            args: Non-empty command argv sequence executed with ``shell=False``.

        Returns:
            completed: Subprocess result with captured stdout and stderr.

        """
        if not args:
            raise ValueError("Shell command requires at least one argument.")
        return subprocess.run(  # noqa: S603 -- Explicit argv with shell=False inside sandbox.
            list(args),
            cwd=self._resolve_cwd(),
            env=self._env,
            text=True,
            capture_output=True,
            timeout=self._timeout_seconds,
            check=False,
        )


class LocalEnvironment:
    """Offline local environment satisfying ``community.types.Environment``."""

    class Config(Fig["LocalEnvironment"]):
        """Configuration for an isolated local workspace environment."""

        command_timeout_seconds: float = 30.0
        """Maximum wall-clock runtime per subprocess command."""

        env: dict[str, str] = field(default_factory=dict[str, str])
        """Optional explicit environment variables passed to shell commands."""

    def __init__(self, config: Config) -> None:
        if config.command_timeout_seconds <= 0:
            raise ValueError("command_timeout_seconds must be positive.")
        self.base_dir: Path | str | None = None
        self.working_dir: Path | str = Path.cwd()
        shell_env = dict(config.env) if config.env else None
        self.shell: Shell = SubprocessShell(
            cwd_provider=self,
            timeout_seconds=config.command_timeout_seconds,
            env=shell_env,
        )
        self.network: Client = Client(transport=MockTransport(_offline_handler))

    async def aclose(self) -> None:
        """Close the sandbox HTTP client cleanly."""
        self.network.close()


class ResourceBudget:
    """Enforces wall-clock and resource limits while recording usage by agent."""

    class Config(Fig["ResourceBudget"]):
        """Configuration for local execution and resource limits."""

        timeout_seconds: float = 60.0
        """Wall-clock ceiling for the run."""

        limits: dict[str, float] = field(default_factory=dict[str, float])
        """Optional hard ceilings keyed by unit name (e.g. ``tokens``, ``usd``)."""

    def __init__(self, config: Config) -> None:
        if config.timeout_seconds <= 0 or not math.isfinite(config.timeout_seconds):
            raise ValueError("timeout_seconds must be a finite positive number.")
        for unit, limit in config.limits.items():
            if not unit.strip() or limit <= 0 or not math.isfinite(limit):
                raise ValueError(f"Invalid positive budget limit for unit {unit!r}.")
        self._timeout_seconds = config.timeout_seconds
        self._limits = dict(config.limits)
        self._usage_by_agent: dict[str, dict[str, float]] = defaultdict(
            lambda: defaultdict(float),
        )
        self._total_usage: dict[str, float] = defaultdict(float)
        self._event = asyncio.Event()
        self.exhausted_reason: str | None = None
        sink = _ACTIVE_BUDGET_SINK.get()
        if sink is not None:
            sink.append(self)

    @property
    def usage_by_agent(self) -> dict[str, dict[str, float]]:
        """Return a snapshot of recorded charges per agent."""
        return {agent: dict(units) for agent, units in self._usage_by_agent.items()}

    @property
    def total_usage(self) -> dict[str, float]:
        """Return a snapshot of cumulative usage across all agents."""
        return dict(self._total_usage)

    def charge(self, amount: float, *, unit: str, agent: str) -> None:
        """Record usage for ``agent`` and trip exhaustion if any ceiling is met.

        Args:
            amount: Non-negative finite quantity consumed.
            unit: Resource unit name (e.g. ``tokens`` or ``wall_seconds``).
            agent: Name of the agent incurring the charge.

        """
        if not unit.strip() or not agent.strip():
            raise ValueError("Budget unit and agent must not be empty.")
        if amount < 0 or not math.isfinite(amount):
            raise ValueError("Budget charge amount must be finite and non-negative.")
        self._usage_by_agent[agent][unit] += amount
        self._total_usage[unit] += amount
        limit = self._limits.get(unit)
        if limit is not None and self._total_usage[unit] >= limit:
            self.exhausted_reason = f"limit_exceeded:{unit}"
            self._event.set()

    async def exhausted(self) -> None:
        """Block until either a unit limit is exceeded or wall-clock timeout hits."""
        try:
            await asyncio.wait_for(self._event.wait(), timeout=self._timeout_seconds)
        except TimeoutError:
            self.exhausted_reason = "wall_clock_timeout"


class MessageBus:
    """In-memory peer switchboard capturing all delivered messages."""

    class Config(Fig["MessageBus"]):
        """Configuration listing valid participating peer keys."""

        peers: tuple[str, ...] = ()
        """Registered agent keys allowed to exchange messages."""

    def __init__(self, config: Config) -> None:
        self._peers = tuple(dict.fromkeys(config.peers))
        self._peer_set = set(self._peers)
        self._messages: list[MessageRecord] = []
        sink = _ACTIVE_BUS_SINK.get()
        if sink is not None:
            sink.append(self)

    @property
    def messages(self) -> tuple[MessageRecord, ...]:
        """Return all delivered messages in chronological order."""
        return tuple(self._messages)

    def list_peers(self, name: str) -> list[str]:
        """Return the registered peers reachable by ``name``."""
        if name not in self._peer_set:
            return []
        return [peer for peer in self._peers if peer != name]

    def send_message(self, content: str, *, sender: str, recipient: str) -> bool:
        """Deliver ``content`` when both participants are known peers.

        Args:
            content: Message text delivered between peers.
            sender: Registered sender agent key.
            recipient: Registered recipient agent key.

        Returns:
            delivered: ``True`` when delivered and recorded, ``False`` otherwise.

        """
        if (
            sender not in self._peer_set
            or recipient not in self._peer_set
            or sender == recipient
        ):
            return False
        self._messages.append(
            MessageRecord(sender=sender, recipient=recipient, content=content),
        )
        return True


def render_agent_prompt(resources: AgentResources) -> str:
    """Render an agent's ordered prompts and injected skills into one prompt string.

    Args:
        resources: Campaign-provided prompts, skills, and runtime handles.

    Returns:
        prompt: Combined UTF-8 prompt text with prompts followed by skills.

    """
    sections = [text for item in resources.prompts if (text := _read_resource(item))]
    for key, resource in sorted(resources.skills.items()):
        body = _read_resource(resource)
        if body:
            sections.append(f"## Skill: {key}\n{body}")
    return "\n\n".join(sections)


class CommandAgent:
    """Generic CLI agent adapter for ``sagent``, ``claude``, ``codex``, or ``gemini``."""

    class Config(Makes["CommandAgent"], AgentConfig):
        """Configuration for running any external CLI agent inside a campaign."""

        command: tuple[str, ...] = ()
        """Argv template supporting ``{prompt}``, ``{prompt_file}``, ``{working_dir}``,
        and ``{agent_name}`` placeholders."""

        fail_on_nonzero: bool = True
        """Raise ``RuntimeError`` when the CLI exits with a non-zero status code."""

        fail_on_timeout: bool = False
        """Raise ``TimeoutError`` on command timeout instead of letting the verifier
        grade any partial outputs written before the deadline."""

    def __init__(self, config: Config) -> None:
        if not config.command:
            raise ValueError("CommandAgent requires a non-empty command.")
        self._command = config.command
        self._fail_on_nonzero = config.fail_on_nonzero
        self._fail_on_timeout = config.fail_on_timeout

    async def run(self, name: str, *, resources: AgentResources) -> None:
        """Render prompts/skills, execute the CLI command off-thread, and log outputs.

        Args:
            name: Agent key in the running campaign.
            resources: Campaign-provided prompts, skills, environment, and budget.

        """
        prompt = render_agent_prompt(resources)
        working_dir = Path(resources.environment.working_dir)
        artifact_dir = (
            Path(resources.environment.base_dir) / "artifacts"
            if resources.environment.base_dir is not None
            else working_dir
        )
        artifact_dir.mkdir(parents=True, exist_ok=True)
        prompt_file = artifact_dir / f"{name}_prompt.txt"
        prompt_file.write_text(prompt, encoding="utf-8")

        values = {
            "prompt": prompt,
            "prompt_file": str(prompt_file),
            "working_dir": str(working_dir),
            "agent_name": name,
        }
        argv = [arg.format_map(values) for arg in self._command]

        started = time.perf_counter()
        try:
            completed = await asyncio.to_thread(resources.environment.shell.run, argv)
        except subprocess.TimeoutExpired as exc:
            elapsed = time.perf_counter() - started
            resources.budget.charge(1.0, unit="command_runs", agent=name)
            resources.budget.charge(elapsed, unit="wall_seconds", agent=name)
            (artifact_dir / f"{name}_stdout.log").write_text(
                _decode_stream(exc.stdout),
                encoding="utf-8",
            )
            (artifact_dir / f"{name}_stderr.log").write_text(
                _decode_stream(exc.stderr),
                encoding="utf-8",
            )
            if self._fail_on_timeout:
                raise TimeoutError(
                    f"CommandAgent {name!r} timed out after {elapsed:.1f}s.",
                ) from exc
            return

        elapsed = time.perf_counter() - started
        resources.budget.charge(1.0, unit="command_runs", agent=name)
        resources.budget.charge(elapsed, unit="wall_seconds", agent=name)
        (artifact_dir / f"{name}_stdout.log").write_text(
            completed.stdout,
            encoding="utf-8",
        )
        (artifact_dir / f"{name}_stderr.log").write_text(
            completed.stderr,
            encoding="utf-8",
        )
        if self._fail_on_nonzero and completed.returncode != 0:
            raise RuntimeError(
                f"CommandAgent {name!r} exited with code {completed.returncode}: "
                f"{completed.stderr.strip()[:200]}",
            )


def _offline_handler(request: Request) -> Response:
    """Reject outbound HTTP calls cleanly inside offline local sandboxes."""
    return Response(
        503,
        json={"error": "offline_local_environment", "url": str(request.url)},
    )


def _read_resource(resource: Path | str) -> str:
    if isinstance(resource, Path) and resource.is_file():
        return (
            resource.read_bytes()
            .decode(
                "utf-8",  # pragma: no mutate[case-insensitive] -- Codec names ignore case.
            )
            .strip()
        )
    return str(resource).strip()


def _decode_stream(data: bytes | str | None) -> str:
    if data is None:
        return ""
    if isinstance(data, bytes):
        return data.decode("utf-8", errors="replace")
    return data
