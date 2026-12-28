"""Small JSON-shaped data contracts shared across Gabriel's core packages."""

from __future__ import annotations

from collections.abc import Mapping

from treekle import PlainTree, from_plain, to_plain


type PlainRecord = Mapping[str, PlainTree]
"""A mapping whose values can cross a Treekle plain-data boundary."""


def plain_dict(value: object) -> dict[str, PlainTree]:
    """Return an untagged plain dictionary of a Treekle value."""
    return from_plain(to_plain(value, target=type(value)), dict[str, PlainTree])


__all__ = ["PlainRecord", "plain_dict"]
