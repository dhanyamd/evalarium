"""Small bindings for Sagent's native command-line argument shapes."""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Iterable


def tool_args(tools: Iterable[str]) -> tuple[str, ...]:
    """Encode one native ``--tools`` option containing all requested tools."""
    names = tuple(tools)
    if not names or any(not name.strip() for name in names):
        raise ValueError("Sagent requires at least one non-empty tool name")
    return ("--tools", *names)


__all__ = ["tool_args"]
