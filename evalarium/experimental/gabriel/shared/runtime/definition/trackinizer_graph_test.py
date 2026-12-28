from pathlib import Path

import shlex

import pytest

from evalarium.experimental.gabriel.shared.runtime.definition.trackinizer_graph import (
    TrackinizerGraph,
)
from evalarium.lib.userdirs import relocated_base_dir_variables


def _target() -> TrackinizerGraph.Config:
    config = TrackinizerGraph.Config()
    config.name = "t"
    return config


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"name": " "}, "name must not be empty"),
        ({"revision": " "}, "revision must not be empty"),
        ({"auth_mode": "other"}, "auth_mode must be"),
    ],
)
def test_a_trackinizer_target_is_checked(
    change: dict[str, object],
    message: str,
) -> None:
    config = _target()
    for name, value in change.items():
        setattr(config, name, value)

    with pytest.raises(ValueError, match=message):
        config.make()


def test_a_bare_target_fills_defaults() -> None:
    target = _target().make()

    assert target.profile == "t"
    assert target.graph == "t"
    assert target.auth_mode == "no-auth"
    assert target.capabilities == ("trackinizer.environment_lifecycle.v1",)
    assert target.execution_environment() == {
        "TRACKINIZER_PROFILE": "t",
        "TRACKINIZER_GRAPH": "t",
    }
    assert target.secret_execution_environment() == {}
    assert not target.endpoint_url()
    assert target.identity() == ((), "t", "t", "no-auth")
    assert "Trax executable" in target.execution_context()


def test_a_full_target_describes_its_client(tmp_path: Path) -> None:
    config = _target()
    config.profile = "p"
    config.graph = "g"
    config.auth_mode = "authenticated"
    config.service_key_name = "k"
    config.database_args = ("--datadir", "d")
    config.revision = "r"
    config.capabilities = ("export",)
    target = config.make()
    target.trax_environment_unset = ("PYTHONPATH",)
    target.url = "http://h:1"
    target.readiness_kind = "Issue"
    target.readiness_min_rows = 2
    target.trax_command = ("bin/trax", "--x")
    target.repository = tmp_path / "repo"
    target.home = tmp_path / "home"
    target.service_key_dir = tmp_path / "keys"
    environment = {
        **relocated_base_dir_variables(tmp_path / "home", bases=("config",)),
        "TRACKINIZER_URL": "http://h:1",
        "TRACKINIZER_PROFILE": "p",
        "TRACKINIZER_GRAPH": "g",
        "TRACKINIZER_TOKEN_FILE": str(tmp_path / "keys" / "k"),
    }

    assert target.execution_environment() == environment
    invocation = shlex.join(
        [
            "env",
            "-u",
            "PYTHONPATH",
            *(f"{name}={value}" for name, value in environment.items()),
            "bin/trax",
            "--x",
        ],
    )
    assert target.trax_invocation() == invocation
    assert target.execution_context()["Trackinizer source"] == str(tmp_path / "repo")
    assert target.endpoint_url() == "http://h:1"
    target.command = ()
    target.trax_command = ()
    assert target.trax_invocation().endswith(" trax")


def test_the_service_key_is_a_secret(tmp_path: Path) -> None:
    named = _target()
    named.service_key_name = "k"
    placed = _target().make()
    placed.service_key_dir = tmp_path
    assert named.make().secret_execution_environment() == {}
    assert placed.secret_execution_environment() == {}

    config = _target()
    config.service_key_name = "k"
    target = config.make()
    target.service_key_dir = tmp_path
    with pytest.raises(RuntimeError, match="was not created"):
        target.secret_execution_environment()
    (tmp_path / "k").write_text("  \n")
    with pytest.raises(RuntimeError, match="is empty"):
        target.secret_execution_environment()
    (tmp_path / "k").write_text("tok\n")
    assert target.secret_execution_environment() == {"TRACKINIZER_TOKEN": "tok"}


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
