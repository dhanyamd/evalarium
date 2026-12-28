import pytest

from evalarium.experimental.gabriel.shared.runtime.definition.execution_budget import (
    ExecutionBudget,
    normalize_duration,
)


@pytest.mark.parametrize(
    ("value", "seconds"),
    [
        (None, None),
        (0, 0.0),
        ("0.5s", 0.5),
        (90, 90.0),
        ("90", 90.0),
        ("1:30", 90.0),
        ("1:00:30", 3630.0),
        ("8m", 480.0),
        (" 1.5H ", 5400.0),
        ("10 s", 10.0),
    ],
)
def test_durations_parse_to_seconds(
    value: float | str | None,
    seconds: float | None,
) -> None:
    assert normalize_duration(value, "d") == seconds


@pytest.mark.parametrize(
    ("value", "error", "message"),
    [
        (True, TypeError, "d must be a number"),
        ("1:2:3:4", ValueError, "seconds, H:M:S, or a unit duration"),
        (-1, ValueError, "d must not be negative"),
        ("8d", ValueError, "could not convert"),
    ],
)
def test_malformed_durations_are_refused(
    value: float | str,
    error: type[Exception],
    message: str,
) -> None:
    with pytest.raises(error, match=message):
        normalize_duration(value, "d")


def test_a_budget_reads_string_durations_at_finalize() -> None:
    config = ExecutionBudget.Config()
    config.max_duration_seconds = "8m"
    config.time_limit = "1:00"
    config.timeout_seconds = "30s"
    config.max_cost_usd = 2.0

    budget = config.make()

    assert budget.max_duration_seconds == 480.0
    assert budget.time_limit == 60.0
    assert budget.timeout_seconds == 30.0
    assert budget.max_cost_usd == 2.0


@pytest.mark.parametrize("cost", [-1.0, 0.0, float("inf"), float("nan")])
def test_a_budget_cost_must_be_a_finite_amount_above_zero(cost: float) -> None:
    config = ExecutionBudget.Config()
    config.max_cost_usd = cost

    with pytest.raises(ValueError, match="finite amount above zero"):
        config.make()


def test_budget_limits_and_sagent_flags() -> None:
    config = ExecutionBudget.Config()
    config.max_duration_seconds = 600
    config.time_limit = "8m"
    config.timeout_seconds = 30
    config.max_cost_usd = 0.5
    budget = config.make()

    assert budget.session_limit() == 480
    assert budget.wait_limit() == 30
    assert budget.bounded_duration(None) == 600
    assert budget.sagent_cli_args() == ("--max-budget-usd", "0.5")
    empty = ExecutionBudget.Config()
    empty.max_duration_seconds = 120
    assert empty.make().session_limit() == 120
    assert empty.make().wait_limit() is None
    assert ExecutionBudget.Config().make().sagent_cli_args() == ()
    with pytest.raises(ValueError, match="exceeds eval max_duration_seconds"):
        budget.bounded_duration(601)
    with pytest.raises(ValueError, match=r"^time_limit\b"):
        ExecutionBudget.Config().make().bounded_duration(-1)


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
