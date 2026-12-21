"""Plain factual data loaders backed by treekle (allow_imports=False)."""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping
from dataclasses import field
from typing import TYPE_CHECKING, Any

import json

from configgle import Dataclass
from treekle import from_plain


if TYPE_CHECKING:
    from pathlib import Path


class LocalRuntimeData(Dataclass):
    """Plain data loaded from gitignored runtime.local.json (allow_imports=False)."""

    scratch_dir: str | None = None
    """Base directory for generated run artifacts and databases."""

    knowop_repo: str | None = None
    """Local path to KnowOp repository checkout."""

    knowop_python: str | None = None
    """Local path to KnowOp Python interpreter."""

    knowop_host: str | None = None
    """Operator-approved KnowOp host identifier."""

    sagent_repo: str | None = None
    """Local path to Sagent repository checkout."""

    priml_repo: str | None = None
    """Local path to PriML repository checkout."""

    priml_python: str | None = None
    """Local path to PriML Python interpreter."""

    trackinizer_repo: str | None = None
    """Local path to Trackinizer repository checkout."""

    values: MutableMapping[str, str] = field(default_factory=dict)
    """Additional local scalar bindings (keys preserved on load)."""


def load_local_runtime(path: Path) -> LocalRuntimeData:
    """Load a gitignored runtime.local.json file safely via treekle."""
    resolved = path.expanduser().resolve()
    raw = json.loads(resolved.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, Mapping):
        raise TypeError(f"local runtime config must be a mapping: {resolved}")
    normalized: dict[str, Any] = {}
    extra: dict[str, str] = {}
    known = {
        "scratch_dir",
        "knowop_repo",
        "knowop_python",
        "knowop_host",
        "sagent_repo",
        "priml_repo",
        "priml_python",
        "trackinizer_repo",
    }
    for key, value in raw.items():
        lowered = str(key).lower()
        if lowered in known and value is not None:
            normalized[lowered] = str(value)
        elif value is not None:
            extra[str(key)] = str(value)
    normalized["values"] = extra
    return from_plain(normalized, LocalRuntimeData, allow_imports=False)


__all__ = ["LocalRuntimeData", "load_local_runtime"]
