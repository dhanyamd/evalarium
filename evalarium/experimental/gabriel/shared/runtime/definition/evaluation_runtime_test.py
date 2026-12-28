import pytest

from evalarium.experimental.gabriel.shared.runtime.definition.evaluation_runtime import (
    EvaluationRuntime,
)
from evalarium.experimental.gabriel.shared.runtime.definition.execution_budget import (
    ExecutionBudget,
)
from evalarium.experimental.gabriel.shared.runtime.definition.knowop_session import (
    KnowOpSession,
)
from evalarium.experimental.gabriel.shared.runtime.definition.sagent_model import (
    SagentModel,
)
from evalarium.experimental.gabriel.shared.runtime.definition.trackinizer import (
    Trackinizer,
)


def test_a_runtime_makes_its_parts() -> None:
    runtime = EvaluationRuntime.Config().make()

    assert isinstance(runtime.knowop, KnowOpSession)
    assert isinstance(runtime.sagent, SagentModel)
    assert isinstance(runtime.budget, ExecutionBudget)
    assert isinstance(runtime.trackinizer, Trackinizer)
    assert runtime.repositories == {}


def test_the_launcher_environment_is_explicit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", "/bin")
    monkeypatch.setenv("LANG", "C")
    monkeypatch.delenv("LC_ALL", raising=False)
    monkeypatch.setenv("SECRET", "s")
    runtime = EvaluationRuntime.Config().make()
    runtime.launcher_environment["EXTRA"] = "e"

    env = runtime.local_launcher_environment()

    assert (env["PATH"], env["LANG"], env["EXTRA"]) == ("/bin", "C", "e")
    assert env["HOME"]
    assert "LC_ALL" not in env
    assert "SECRET" not in env


def test_the_launcher_needs_its_required_variables(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("PATH")
    runtime = EvaluationRuntime.Config().make()
    runtime.launcher_environment_required = ("HOME", "PATH", "NEEDED")
    runtime.launcher_environment["NEEDED"] = ""

    with pytest.raises(ValueError, match="variables: PATH, NEEDED"):
        runtime.local_launcher_environment()


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
