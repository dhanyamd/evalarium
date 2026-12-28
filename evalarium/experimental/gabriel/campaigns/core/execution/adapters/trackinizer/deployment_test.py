from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

import contextlib
import os
import subprocess
import time

import pytest

from evalarium.experimental.gabriel.campaigns.core.execution.adapters.trackinizer.deployment import (
    LocalTrackinizerDeployment,
)
from evalarium.experimental.gabriel.shared.runtime import (
    TrackinizerDeployment,
    TrackinizerGraph,
)
from evalarium.lib.userdirs import relocated_base_dir_variables


if TYPE_CHECKING:
    from treekle import PlainTree


_DEPLOYMENT_FIELDS: dict[int, dict[str, object]] = {}


def _target(**fields: object) -> TrackinizerGraph:
    config = TrackinizerGraph.Config()
    config.name = "t"
    instance_fields: dict[str, object] = {}
    deployment_fields: dict[str, object] = {}
    for name, value in fields.items():
        if name in {"start_server", "isolate_datadir_per_run"}:
            deployment_fields[name] = value
        elif hasattr(config, name):
            setattr(config, name, value)
        else:
            instance_fields[name] = value
    target = config.make()
    for name, value in instance_fields.items():
        setattr(target, name, value)
    _DEPLOYMENT_FIELDS[id(target)] = deployment_fields
    return target


@dataclass(slots=True, kw_only=True)
class _Probe:
    """Reports the server down for ``down`` calls, or until ``ready`` has text."""

    down: int = 0
    ready: Path | None = None
    calls: list[tuple[str, float]] = field(default_factory=list[tuple[str, float]])

    def __call__(self, url: str, timeout: float) -> dict[str, PlainTree]:
        self.calls.append((url, timeout))
        waiting = self.ready is not None and not (
            self.ready.exists() and self.ready.read_text()
        )
        if len(self.calls) <= self.down or waiting:
            raise RuntimeError(f"down: {url}")
        return {"version": "v"}


@dataclass(slots=True, kw_only=True)
class _AwaitServer:
    """Instead of sleeping, waits briefly on the started server process itself."""

    deployment: LocalTrackinizerDeployment | None = None
    seconds: list[float] = field(default_factory=list[float])

    def __call__(self, seconds: float) -> None:
        self.seconds.append(seconds)
        process = None if self.deployment is None else self.deployment._server_process
        if process is not None:
            with contextlib.suppress(subprocess.TimeoutExpired):
                process.wait(timeout=0.01)


def _deployment(
    target: TrackinizerGraph,
    probe: _Probe,
    *,
    environment: dict[str, str] | None = None,
    waits: _AwaitServer | None = None,
    real_time: bool = False,
    url: str = "",
    start_server: bool = False,
    isolate_datadir_per_run: bool = False,
) -> LocalTrackinizerDeployment:
    waits = waits or _AwaitServer()
    flags = _DEPLOYMENT_FIELDS.get(id(target), {})
    config = TrackinizerDeployment.Config()
    config.url = url or target.url
    config.start_server = start_server or bool(flags.get("start_server"))
    config.isolate_datadir_per_run = isolate_datadir_per_run or bool(
        flags.get("isolate_datadir_per_run"),
    )
    deployment = LocalTrackinizerDeployment(config.make())
    deployment.bind(
        target,
        environment=environment,
        probe=probe,
        probe_timeout=1.0,
        sleep=time.sleep if real_time else waits,
    )
    if real_time:
        waits.deployment = deployment
    return deployment


def _server(tmp_path: Path, body: str) -> tuple[str, ...]:
    script = tmp_path / "server"
    script.write_text(f'#!/bin/sh\necho "$@"\n{body}\n')
    script.chmod(0o755)
    return (str(script),)


def test_shared_databases_are_kept(tmp_path: Path) -> None:
    target = _target(database_args=("--datadir", "/shared"))

    assert _deployment(target, _Probe()).database_args_for_run(tmp_path) == (
        "--datadir",
        "/shared",
    )


def test_an_isolated_run_gets_its_own_database(tmp_path: Path) -> None:
    target = _target(
        database_args=("--engine", "pglite", "--datadir", "/shared", "--x"),
        isolate_datadir_per_run=True,
    )

    args = _deployment(target, _Probe()).database_args_for_run(tmp_path / "run")

    assert args == (
        "--engine",
        "pglite",
        "--datadir",
        str((tmp_path / "run" / "trackinizer-data").resolve()),
        "--x",
    )


def test_isolation_adds_a_run_datadir(tmp_path: Path) -> None:
    target = _target(database_args=("--engine", "pglite"), isolate_datadir_per_run=True)

    assert _deployment(target, _Probe()).database_args_for_run(tmp_path) == (
        "--engine",
        "pglite",
        "--datadir",
        str((tmp_path / "trackinizer-data").resolve()),
    )


def test_isolation_needs_a_datadir_value(tmp_path: Path) -> None:
    target = _target(database_args=("--datadir",), isolate_datadir_per_run=True)

    with pytest.raises(RuntimeError, match="requires --datadir"):
        _deployment(target, _Probe()).database_args_for_run(tmp_path)


def test_a_target_without_a_url_needs_no_server(tmp_path: Path) -> None:
    probe = _Probe()

    _deployment(_target(), probe).ensure_server(evidence_dir=tmp_path, database_args=())

    assert probe.calls == []


def test_a_running_server_is_reused(tmp_path: Path) -> None:
    probe = _Probe()
    deployment = _deployment(_target(url="http://127.0.0.1:1"), probe)

    deployment.ensure_server(evidence_dir=tmp_path, database_args=())

    assert probe.calls == [("http://127.0.0.1:1", 1.0)]
    assert not deployment.stop()


def test_an_isolated_run_refuses_a_running_server(tmp_path: Path) -> None:
    target = _target(
        url="http://127.0.0.1:1",
        isolate_datadir_per_run=True,
        start_server=True,
    )

    with pytest.raises(RuntimeError, match="already in use for isolated run"):
        _deployment(target, _Probe()).ensure_server(
            evidence_dir=tmp_path,
            database_args=(),
        )


def test_a_down_server_this_target_does_not_start_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="down"):
        _deployment(_target(url="http://127.0.0.1:1"), _Probe(down=1)).ensure_server(
            evidence_dir=tmp_path,
            database_args=(),
        )


def test_a_server_is_started_and_awaited(tmp_path: Path) -> None:
    keys = tmp_path / "keys" / "server"
    ready = tmp_path / "ready"
    target = _target(
        command=_server(
            tmp_path,
            'echo "$TRACKINIZER_SERVICE_KEYS $TRACKINIZER_SERVICE_KEY_DIR"\n'
            f"echo err >&2\necho ok > {ready}\nexec sleep 30",
        ),
        url="http://127.0.0.1:8765",
        start_server=True,
        auth_mode="authenticated",
        service_key_name="k",
        service_key_dir=keys,
    )
    for _ in range(2):
        ready.unlink(missing_ok=True)
        probe = _Probe(down=1, ready=ready)
        deployment = _deployment(
            target,
            probe,
            environment={"PATH": os.environ["PATH"]},
            real_time=True,
        )

        deployment.ensure_server(
            evidence_dir=tmp_path,
            database_args=("--datadir", "d"),
        )

        assert deployment.stop()
        assert len(probe.calls) >= 2
        assert set(probe.calls) == {("http://127.0.0.1:8765", 1.0)}
        assert (tmp_path / "trackinizer-server.log").read_text() == (
            "--datadir d --host 127.0.0.1 --port 8765 --auth --log-level INFO\n"
            f"k:writer {keys}\nerr\n"
        )


def test_a_server_that_exits_is_reported(tmp_path: Path) -> None:
    target = _target(
        command=_server(tmp_path, 'echo "keys=$TRACKINIZER_SERVICE_KEYS"\nexit 1'),
        url="http://127.0.0.1:8765",
        start_server=True,
        service_key_name="k",
    )
    deployment = _deployment(target, _Probe(down=1000), real_time=True)

    with pytest.raises(RuntimeError, match="Trackinizer server exited"):
        deployment.ensure_server(evidence_dir=tmp_path, database_args=())
    assert (tmp_path / "trackinizer-server.log").read_text() == (
        "--host 127.0.0.1 --port 8765 --no-auth --log-level INFO\nkeys=\n"
    )


def test_a_server_that_never_answers_is_stopped(tmp_path: Path) -> None:
    target = _target(
        command=_server(tmp_path, "exec sleep 30"),
        url="http://127.0.0.1:8765",
        start_server=True,
    )
    probe = _Probe(down=1000)
    waits = _AwaitServer()
    deployment = _deployment(target, probe, waits=waits)

    with pytest.raises(RuntimeError, match="did not become ready"):
        deployment.ensure_server(evidence_dir=tmp_path, database_args=())
    assert not deployment.stop()
    assert probe.calls == 61 * [("http://127.0.0.1:8765", 1.0)]
    assert waits.seconds == 60 * [0.5]


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"url": "http://host-only"}, "URL with host and port"),
        ({"auth_mode": "authenticated"}, "requires service_key_name"),
        (
            {"auth_mode": "authenticated", "service_key_name": "k"},
            "requires service_key_name",
        ),
    ],
)
def test_a_started_server_needs_an_address_and_keys(
    tmp_path: Path,
    fields: dict[str, object],
    message: str,
) -> None:
    target = _target(
        **{
            "command": (str(tmp_path / "absent"),),
            "url": "http://127.0.0.1:1",
            "start_server": True,
            **fields,
        },
    )

    with pytest.raises(RuntimeError, match=message):
        _deployment(target, _Probe(down=1)).ensure_server(
            evidence_dir=tmp_path,
            database_args=(),
        )


def test_a_server_ignoring_termination_is_killed(tmp_path: Path) -> None:
    ready = tmp_path / "ready"
    target = _target(
        command=_server(tmp_path, f"trap '' TERM\necho ok > {ready}\nexec sleep 30"),
        url="http://127.0.0.1:8765",
        start_server=True,
    )
    deployment = _deployment(target, _Probe(down=1, ready=ready), real_time=True)
    deployment.ensure_server(evidence_dir=tmp_path, database_args=())

    assert deployment.stop(grace_seconds=0.01)


@dataclass(slots=True, kw_only=True)
class _Process:
    """A started server that records how it was stopped."""

    events: list[str] = field(default_factory=list[str])
    waits: list[float | None] = field(default_factory=list[float | None])

    def poll(self) -> int | None:
        return None

    def terminate(self) -> None:
        self.events.append("terminate")

    def kill(self) -> None:
        self.events.append("kill")

    def wait(self, timeout: float | None = None) -> int:
        self.waits.append(timeout)
        return 0


@dataclass(slots=True, kw_only=True)
class _Popen:
    process: _Process = field(default_factory=_Process)

    def __call__(self, args: list[str], **options: object) -> _Process:
        del args, options
        return self.process


def test_stopping_waits_ten_seconds_by_default(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    popen = _Popen()
    monkeypatch.setattr(subprocess, "Popen", popen)
    target = _target(url="http://127.0.0.1:8765", start_server=True)
    deployment = _deployment(target, _Probe(down=1))
    deployment.ensure_server(evidence_dir=tmp_path, database_args=())

    assert deployment.stop()
    assert popen.process.events == ["terminate"]
    assert popen.process.waits == [10.0]


@dataclass(slots=True, kw_only=True)
class _Trax:
    calls: list[tuple[list[str], dict[str, str]]] = field(
        default_factory=list[tuple[list[str], dict[str, str]]],
    )
    options: list[dict[str, object]] = field(default_factory=list[dict[str, object]])

    def __call__(
        self,
        command: list[str],
        *,
        env: dict[str, str],
        **options: object,
    ) -> subprocess.CompletedProcess[str]:
        self.calls.append((command, env))
        self.options.append(options)
        return subprocess.CompletedProcess(command, 0, "", "")


def test_an_authenticated_profile_points_trax_at_the_server(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    trax = _Trax()
    monkeypatch.setattr(subprocess, "run", trax)
    (tmp_path / "k").write_text(" token \n")
    target = _target(
        trax_command=("trax", "--x"),
        auth_mode="authenticated",
        profile="p",
        url="http://h:1",
        service_key_name="k",
        service_key_dir=tmp_path,
        home=tmp_path / "home",
        trax_environment_unset=("DROP",),
    )
    monkeypatch.setenv("DROP", "x")

    _deployment(target, _Probe()).configure_profile()

    assert [command for command, _ in trax.calls] == [
        ["trax", "profile", "p", "url", "to", "http://h:1"],
        ["trax", "profile", "p", "token", "to", "token"],
    ]
    assert trax.options == 2 * [{"check": True, "capture_output": True, "text": True}]
    kept = {name: value for name, value in os.environ.items() if name != "DROP"}
    assert trax.calls[0][1] == kept | relocated_base_dir_variables(
        tmp_path / "home",
        bases=("config",),
    )


def test_an_explicit_environment_is_used_as_is(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    trax = _Trax()
    monkeypatch.setattr(subprocess, "run", trax)
    (tmp_path / "k").write_text("token")
    target = _target(
        auth_mode="authenticated",
        profile="p",
        url="http://h:1",
        service_key_name="k",
        service_key_dir=tmp_path,
    )

    _deployment(target, _Probe(), environment={"ONLY": "1"}).configure_profile()

    assert trax.calls[0] == (
        ["trackinizer", "profile", "p", "url", "to", "http://h:1"],
        {"ONLY": "1"},
    )


@pytest.mark.parametrize(
    ("fields", "key_dir", "message"),
    [
        ({"url": "http://h:1"}, False, "requires a service key"),
        ({"profile": "p"}, False, "requires profile and URL"),
        ({"profile": "p", "url": "http://h:1"}, False, "requires a service key"),
        (
            {"profile": "p", "url": "http://h:1", "service_key_name": "k"},
            False,
            "requires a service key",
        ),
        ({"profile": "p", "url": "http://h:1"}, True, "requires a service key"),
        (
            {"profile": "p", "url": "http://h:1", "service_key_name": "absent"},
            True,
            "service key was not created",
        ),
    ],
)
def test_an_authenticated_profile_needs_its_parts(
    tmp_path: Path,
    fields: dict[str, object],
    key_dir: bool,
    message: str,
) -> None:
    target = _target(
        auth_mode="authenticated",
        service_key_dir=tmp_path if key_dir else None,
        **fields,
    )

    with pytest.raises(RuntimeError, match=message):
        _deployment(target, _Probe()).configure_profile()


def test_an_unauthenticated_target_needs_no_profile() -> None:
    _deployment(_target(auth_mode="no-auth"), _Probe()).configure_profile()


def test_deployment_setters_update_the_bound_settings() -> None:
    deployment = LocalTrackinizerDeployment(TrackinizerDeployment.Config().make())
    deployment.url = "http://127.0.0.1:9"
    deployment.start_server = True
    deployment.isolate_datadir_per_run = True

    assert deployment.url == "http://127.0.0.1:9"
    assert deployment.start_server
    assert deployment.isolate_datadir_per_run


def test_unbound_deployment_requires_a_target_and_probe(tmp_path: Path) -> None:
    deployment = LocalTrackinizerDeployment(TrackinizerDeployment.Config().make())
    with pytest.raises(RuntimeError, match="bound graph target"):
        deployment.database_args_for_run(tmp_path)
    with pytest.raises(RuntimeError, match="bound readiness probe"):
        deployment._require_probe()


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
