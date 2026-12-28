from pathlib import Path
from subprocess import CompletedProcess

import pytest

from evalarium.experimental.gabriel.campaigns.core.execution.adapters.trackinizer.send import (
    send_agent_prompt,
)


def test_send_agent_prompt_requires_a_profile(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="profile is required"):
        send_agent_prompt(
            trax=tmp_path / "trax",
            profile="",
            session_id="s",
            prompt="go",
        )


def test_send_agent_prompt_runs_trax_send(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recorded: dict[str, object] = {}

    def fake_run(command: list[str], **kwargs: object) -> CompletedProcess[str]:
        recorded["command"] = command
        recorded["kwargs"] = kwargs
        return CompletedProcess(command, 0, "ok", "")

    monkeypatch.setattr(
        "evalarium.experimental.gabriel.campaigns.core.execution.adapters.trackinizer.send.subprocess.run",
        fake_run,
    )
    trax = tmp_path / "trax"
    completed = send_agent_prompt(
        trax=trax,
        profile="p",
        session_id="abc",
        prompt="do the work",
        cwd=tmp_path,
        environment={"A": "1"},
        timeout_seconds=3.0,
    )

    assert completed.returncode == 0
    assert recorded["command"] == [
        str(trax),
        "--profile",
        "p",
        "send",
        "Agent#abc",
        "do the work",
    ]
    kwargs = recorded["kwargs"]
    assert isinstance(kwargs, dict)
    assert kwargs["cwd"] == tmp_path
    assert kwargs["env"] == {"A": "1"}
    assert kwargs["timeout"] == 3.0


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
