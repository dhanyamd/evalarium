"""Thin binding to KnowOp's native Sagent launcher.

KnowOp owns session creation, host placement, time limits, identity, and
stopping. This module constructs the documented ``knowop run`` command, reads
status, downloads a session journal, stops a session, and owns a managed host
connection. Prompt delivery, wait, retry, and timeout policy live in
``run.py``.
"""
# pyright: reportAny=false, reportExplicitAny=false, reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownVariableType=false

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO

import os
import re
import signal
import subprocess
import time


class KnowOpDeploymentError(RuntimeError):
    """The selected KnowOp server cannot provide the requested transport.

    A distinct error makes a failed deployment or unsupported native capability
    clear campaign evidence. KnowOp still owns the underlying server error and
    transport behavior.
    """


class KnowOpExecutionTimeout(TimeoutError):  # noqa: N818 -- Renaming would break the public API.
    """A native KnowOp launch or wait exceeded its operator timeout.

    It carries the session id and downloaded journal so a timed-out run remains
    visible in its receipt. KnowOp still owns stopping the session.
    """

    def __init__(
        self,
        message: str,
        *,
        session_id: str | None = None,
        session_log: Path | None = None,
    ) -> None:
        """Keep native session evidence attached to the timeout."""
        super().__init__(message)
        self.session_id = session_id
        self.session_log = session_log


class KnowOpHostConnection:  # pragma: no cover -- live KnowOp transport boundary.
    """Own one foreground host connection for a native campaign run.

    When a campaign requests a managed host, this starts the documented KnowOp
    connection, waits for the selected host to come online, and stops the
    connection during cleanup. KnowOp owns the host service and protocol.
    """

    def __init__(self, process: subprocess.Popen[str], log_path: Path) -> None:
        """Remember the native process and its campaign log."""
        self._process = process
        self.log_path = log_path

    @classmethod
    def start(
        cls,
        *,
        knowop: Path,
        profile: str,
        host: str,
        environment: Mapping[str, str],
        log_path: Path,
        timeout_seconds: float = 30.0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> KnowOpHostConnection:
        """Start the native connection and wait for the selected host online.

        Args:
          knowop: The KnowOp CLI.
          profile: The KnowOp profile.
          host: The host to connect as.
          environment: The connection process's environment.
          log_path: Where the connection logs; its parent is created.
          timeout_seconds: How long to wait for the host to come online.
          sleep: Waits between status checks.

        Returns:
          connection: The running connection.

        Raises:
          KnowOpDeploymentError: If the connection exits, or the host does not
            come online in time.

        """
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("wb") as handle:
            process = subprocess.Popen(  # noqa: S603 -- The argv is the KnowOp CLI's own.
                [
                    str(knowop),
                    "--profile",
                    profile,
                    "connect",
                    "--foreground",
                    "--name",
                    host,
                    "--force-user-env",
                ],
                env=dict(environment),
                stdout=handle,
                stderr=subprocess.STDOUT,
                text=True,
            )
            if _await_host(
                process,
                handle,
                knowop=knowop,
                profile=profile,
                host=host,
                environment=environment,
                timeout_seconds=timeout_seconds,
                sleep=sleep,
            ):
                return cls(process, log_path)
        raise KnowOpDeploymentError(
            f"KnowOp host {host!r} did not become online; see {log_path}",
        )

    def stop(self, *, grace_seconds: float = 10.0) -> None:
        """Stop the managed native connection during campaign cleanup.

        Args:
          grace_seconds: How long to wait after an interrupt before terminating.

        """
        if self._process.poll() is not None:
            return
        self._process.send_signal(signal.SIGINT)
        try:
            self._process.wait(timeout=grace_seconds)
        except subprocess.TimeoutExpired:
            self._process.terminate()
            self._process.wait(timeout=grace_seconds)


@dataclass(frozen=True, slots=True, kw_only=True)
class KnowOpRunSpec:
    """Inputs for one native ``knowop run`` invocation.

    ``sagent_args`` are deliberately opaque. Sagent parses them; Rekursiv does
    not duplicate Sagent's provider, model, tool, or budget configuration.
    KnowOp and Sagent own the meaning of the command flags and session fields.
    """

    knowop: Path
    sagent_args: tuple[str, ...] = ()
    cwd: Path | None = None
    profile: str = ""
    host: str = ""
    check_connection: bool = False
    remote_cwd: str = ""
    environment: Mapping[str, str] | None = None
    """Environment for the local launcher; ``None`` inherits this process's."""

    session_environment: Mapping[str, str] = field(default_factory=dict[str, str])
    """Explicit non-secret environment to carry into the remote session."""

    session_environment_mode: str = "prompt"
    """Whether to use native ``--env`` or the system-prompt channel."""

    system_prompt: str = ""
    """Campaign instructions appended through KnowOp's native Sagent flag."""

    initial_prompt: str = ""
    """First user task delivered through KnowOp's native session relay."""

    session_name: str = ""
    """Optional Chat name for the native session."""

    trax: Path | None = None
    """Native ``trax`` executable used for session input delivery."""

    time_limit: str = ""
    """KnowOp's native wall-clock limit, passed before the ``--`` separator."""

    timeout_seconds: float | None = None
    launch_attempts: int = 2
    launch_retry_delay_seconds: float = 1.0
    wait: bool = False
    log_path: Path | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class KnowOpRunResult:
    """Native KnowOp identity and process facts, not a duplicate session model.

    These facts feed receipts and failure evidence; KnowOp remains the source of
    truth for the session itself.
    """

    session_id: str | None
    command: tuple[str, ...]
    returncode: int
    log_path: Path
    waited: bool = False


def validate_knowop_connection(
    spec: KnowOpRunSpec,
) -> None:  # pragma: no cover -- live KnowOp launch boundary.
    """Fail before launch when the selected native host is offline.

    It asks KnowOp's status command rather than reimplementing KnowOp's host
    registry or connection protocol.

    Args:
      spec: The launch; its host, or else the current computer, must be online.

    Raises:
      KnowOpDeploymentError: If the status command fails or the host is offline.

    """
    result = _run(spec, [str(spec.knowop), *_profile(spec), "status"])
    output = result.stdout + result.stderr
    if result.returncode:
        raise KnowOpDeploymentError(
            f"KnowOp status failed before session launch: {output.strip()}",
        )
    if spec.host:
        if not _host_online(output, spec.host):
            raise KnowOpDeploymentError(
                f"KnowOp host {spec.host!r} is not online; "
                "connect the approved host first",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
    elif not re.search(
        r"^host:\s+\S+\s+online.*\(this computer\)",
        output,
        re.MULTILINE,
    ):
        raise KnowOpDeploymentError(
            "KnowOp has no online current host; connect the approved computer first",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
        )


def run_command(spec: KnowOpRunSpec) -> list[str]:
    """Build the documented ``knowop run --headless`` argv for ``spec``.

    Args:
      spec: The launch.

    Returns:
      command: The KnowOp argv.

    """
    command = [str(spec.knowop), *_profile(spec), "run", "--headless"]
    if spec.session_name:
        command.extend(("--name", spec.session_name))
    if spec.time_limit:
        command.extend(("--time", _knowop_time_limit(spec.time_limit)))
    if spec.session_environment_mode == "native":
        for name, value in sorted(spec.session_environment.items()):
            command.extend(("--env", f"{name}={value}"))
    if spec.host:
        command.extend(("--on", spec.host))
    if spec.remote_cwd:
        command.extend(("--cwd", spec.remote_cwd))
    system_prompt = ("--append-system-prompt", spec.system_prompt)
    command.extend(
        ("--", *(system_prompt if spec.system_prompt else ()), *spec.sagent_args),
    )
    return command


def status_command(spec: KnowOpRunSpec, *, needed: str = "") -> list[str]:
    """Build ``knowop status`` for wait or connection checks."""
    return [str(spec.knowop), *_profile(spec, needed=needed), "status"]


def stop_command(spec: KnowOpRunSpec, session_id: str) -> list[str]:
    """Build ``knowop run --stop`` for one session."""
    return [str(spec.knowop), *_profile(spec), "run", "--stop", session_id]


def session_id(output: str) -> str | None:
    """Return the first session UUID KnowOp printed, if any.

    Args:
      output: Combined KnowOp stdout and stderr.

    Returns:
      session: The first UUID, or ``None`` when none was printed.

    """
    found = re.search(
        r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}"
        r"-[0-9a-fA-F]{12}\b",
        output,
    )
    return None if found is None else found.group(0)


def launch_once(
    spec: KnowOpRunSpec,
    command: list[str],
) -> subprocess.CompletedProcess[str]:
    """Run ``knowop run`` once, reporting a timeout as a launch timeout.

    Args:
      spec: The launch.
      command: The ``knowop run`` argv.

    Returns:
      completed: The KnowOp process result.

    Raises:
      KnowOpExecutionTimeout: If the launch exceeds ``spec.timeout_seconds``.

    """
    try:
        return _run(spec, command)
    except subprocess.TimeoutExpired as error:
        raise KnowOpExecutionTimeout(
            f"KnowOp launch exceeded {spec.timeout_seconds}s before returning a session",
        ) from error


def download_session(
    spec: KnowOpRunSpec,
    *,
    session_id: str,
    destination: Path,
) -> Path | None:
    """Preserve the native session journal before a timed-out wait is stopped.

    Args:
      spec: The launch.
      session_id: The KnowOp session UUID.
      destination: Where to write the downloaded journal.

    Returns:
      path: ``destination`` when the journal was written, otherwise ``None``.

    """
    if not spec.profile:
        return None
    command = [
        *_profile(spec),
        "session",
        "download",
        session_id,
        "-o",
        str(destination),
    ]
    try:
        downloaded = _run(spec, [str(spec.knowop), *command], timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return destination if downloaded.returncode == 0 and destination.is_file() else None


def _await_host(
    process: subprocess.Popen[str],
    handle: BinaryIO,
    *,
    knowop: Path,
    profile: str,
    host: str,
    environment: Mapping[str, str],
    timeout_seconds: float,
    sleep: Callable[[float], None],
) -> bool:
    """Poll KnowOp's status until ``host`` is online; stop the connection if not."""
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise KnowOpDeploymentError(
                f"KnowOp host connection exited; see {handle.name}",
            )
        status = subprocess.run(  # noqa: S603 -- The argv is the KnowOp CLI's own.
            [str(knowop), "--profile", profile, "status"],
            env=dict(environment),
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
        if _host_online(status.stdout + status.stderr, host):
            return True
        sleep(0.5)
    process.send_signal(signal.SIGINT)
    process.wait(timeout=10)
    return False


__all__ = [
    "KnowOpDeploymentError",
    "KnowOpExecutionTimeout",
    "KnowOpHostConnection",
    "KnowOpRunResult",
    "KnowOpRunSpec",
    "validate_knowop_connection",
]


def _profile(spec: KnowOpRunSpec, *, needed: str = "") -> tuple[str, ...]:
    """Return ``--profile NAME``, required when ``needed`` names a purpose."""
    if spec.profile:
        return ("--profile", spec.profile)
    if needed:
        raise ValueError(f"KnowOp profile is required for {needed}")
    return ()


def _host_online(output: str, host: str) -> bool:
    """Return whether KnowOp's status lists ``host`` online."""
    return (
        re.search(
            rf"^host:\s+{re.escape(host)}\s+online(?:,|\s|$)",
            output,
            re.MULTILINE,
        )
        is not None
    )


def _run(
    spec: KnowOpRunSpec,
    command: list[str],
    *,
    timeout: float | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run one KnowOp command in the spec's folder and launcher environment."""
    return subprocess.run(  # noqa: S603 -- The argv is the KnowOp CLI's own.
        command,
        cwd=spec.cwd,
        env=dict(os.environ if spec.environment is None else spec.environment),
        capture_output=True,
        text=True,
        timeout=spec.timeout_seconds if timeout is None else timeout,
        check=False,
    )


def _knowop_time_limit(value: str) -> str:
    """Write campaign seconds as KnowOp's ``minutes:seconds``; pass other text on."""
    text = value.strip()
    try:
        seconds = float(text)
    except ValueError:
        return text
    if not seconds.is_integer() or seconds <= 0:
        raise ValueError(f"KnowOp time limit must be positive whole seconds: {value!r}")
    minutes, remainder = divmod(int(seconds), 60)
    return f"{minutes}:{remainder:02d}"
