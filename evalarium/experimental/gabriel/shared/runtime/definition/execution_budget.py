"""Execution budgets for one evaluation run."""

from __future__ import annotations

from typing import Self, cast, override

import math
import re

from configgle import Fig


def normalize_duration(value: float | str | None, name: str) -> float | None:
    """Parse a duration into seconds.

    Args:
      value: Seconds; ``M:S`` or ``H:M:S``; or an amount with an ``s``, ``m``,
        or ``h`` unit (``8m``, ``1.5h``).
      name: The setting's name, for errors.

    Returns:
      seconds: The duration, or ``None`` when ``value`` is.

    Raises:
      TypeError: If ``value`` is a bool.
      ValueError: If ``value`` is malformed or negative.

    """
    if value is None:
        return None
    if isinstance(value, bool):
        raise TypeError(f"{name} must be a number")
    if isinstance(value, str) and ":" in value:
        parts = [float(part) for part in value.split(":")]
        if len(parts) not in {2, 3}:
            raise ValueError(f"{name} must be seconds, H:M:S, or a unit duration")
        result = cast(
            float,
            sum(part * 60**power for power, part in enumerate(reversed(parts))),
        )
    elif isinstance(value, str) and (
        match := re.fullmatch(
            r"(?P<amount>\d+(?:\.\d+)?)\s*(?P<unit>[smh])",
            value.strip().lower(),
        )
    ):
        result = float(match["amount"]) * {"s": 1, "m": 60, "h": 3600}[match["unit"]]
    else:
        result = float(value)
    if result < 0:
        raise ValueError(f"{name} must not be negative")
    return result


class ExecutionBudget:
    """Normalized execution bounds for one eval run."""

    class Config(Fig["ExecutionBudget"]):
        max_duration_seconds: float | str | None = None
        """Maximum wall-clock duration in seconds (also accepts '8m', '1:30')."""

        max_cost_usd: float | None = None
        """Maximum Sagent spend in USD; None means unbounded."""

        time_limit: float | str | None = None
        """Requested KnowOp session limit; None uses ``max_duration_seconds``."""

        timeout_seconds: float | str | None = None
        """How long the launcher waits for completion; None uses the session limit."""

        @override
        def finalize(self) -> Self:
            if isinstance(self.max_duration_seconds, str):
                self.max_duration_seconds = normalize_duration(
                    self.max_duration_seconds,
                    "max_duration_seconds",
                )
            if isinstance(self.time_limit, str):
                self.time_limit = normalize_duration(self.time_limit, "time_limit")
            if isinstance(self.timeout_seconds, str):
                self.timeout_seconds = normalize_duration(
                    self.timeout_seconds,
                    "timeout_seconds",
                )
            return super().finalize()

    def __init__(self, config: Config) -> None:
        if config.max_cost_usd is not None and (
            not math.isfinite(config.max_cost_usd) or config.max_cost_usd <= 0
        ):
            raise ValueError(
                "max_cost_usd must be a finite amount above zero",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        self.max_duration_seconds = normalize_duration(
            config.max_duration_seconds,
            "max_duration_seconds",
        )
        self.max_cost_usd = config.max_cost_usd
        self.time_limit = normalize_duration(config.time_limit, "time_limit")
        self.timeout_seconds = normalize_duration(
            config.timeout_seconds,
            "timeout_seconds",
        )

    def bounded_duration(self, requested: float | str | None) -> float | None:
        """Return a requested duration, checked against this budget.

        Args:
          requested: The duration asked for, in any form ``normalize_duration``
            reads; ``None`` asks for the budget's own bound.

        Returns:
          seconds: The requested duration, or the budget's bound.

        Raises:
          ValueError: If the request exceeds the budget.

        """
        value = normalize_duration(requested, "time_limit")
        if value is None:
            return self.max_duration_seconds
        if self.max_duration_seconds is not None and value > self.max_duration_seconds:
            raise ValueError(
                "requested execution time exceeds eval max_duration_seconds: "  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
                f"{value} > {self.max_duration_seconds}",
            )
        return value

    def session_limit(self) -> float | None:
        """Return the KnowOp session limit bounded by this budget.

        Returns:
          seconds: ``time_limit`` when set, otherwise ``max_duration_seconds``.

        """
        return self.bounded_duration(self.time_limit)

    def wait_limit(self) -> float | None:
        """Return the launcher wait bounded by this budget.

        Returns:
          seconds: ``timeout_seconds`` when set, otherwise ``None``.

        """
        if self.timeout_seconds is None:
            return None
        return self.bounded_duration(self.timeout_seconds)

    def sagent_cli_args(self) -> tuple[str, ...]:
        """Render the Sagent spend cap as CLI flags.

        Returns:
          args: ``--max-budget-usd`` and the cap, or empty when unbounded.

        """
        if self.max_cost_usd is None:
            return ()
        return ("--max-budget-usd", f"{self.max_cost_usd:g}")


__all__ = ["ExecutionBudget", "normalize_duration"]
