"""Load operator-local launch settings without changing portable campaigns."""

from __future__ import annotations

from collections.abc import MutableMapping  # noqa: TC003 -- Treekle resolves the runtime annotation.
from dataclasses import field
from typing import TYPE_CHECKING

from configgle import Dataclass
from treekle import from_plain, json_loads


if TYPE_CHECKING:
    from pathlib import Path


class LocalRuntimeTarget(Dataclass):
    """One operator-selected checkout or interpreter.

    This is the small, local counterpart of the richer runtime target owned by
    an evaluation. It contains paths chosen on the current machine; revisions,
    capabilities, and launch policy remain in the typed evaluation runtime.
    """

    repository: str = ""
    """Local repository or worktree path."""

    python: str = ""
    """Python interpreter used with the local checkout."""

    executable: str = ""
    """Optional executable path for a native launcher."""

    revision: str = ""
    """Optional expected revision, when the operator pins one locally."""

    home: str = ""
    """Optional Trackinizer home whose config directory holds trax profiles."""

    service_key_dir: str = ""
    """Optional directory holding Trackinizer service keys."""

    url: str = ""
    """Optional Trackinizer endpoint when this evaluation attaches to a server."""


class LocalKnowOpTarget(LocalRuntimeTarget):
    """Local KnowOp checkout plus the approved host and profile selection."""

    host: str = ""
    """Operator-approved KnowOp host identifier."""

    profile: str = ""
    """Saved KnowOp profile for the server this operator logs in to."""


class LocalRuntimeData(Dataclass):
    """Machine-specific settings needed to launch a real campaign.

    Campaign definitions are portable and committed. This object keeps local
    repository paths, Python interpreters, host choices, and scratch storage
    outside those definitions. Operators can therefore run the same campaign
    on different machines without committing their local environment.
    """

    scratch_dir: str = ""
    """Base directory for generated run artifacts and databases."""

    knowop: LocalKnowOpTarget = field(default_factory=LocalKnowOpTarget)
    """Local KnowOp checkout, interpreter, executable, host, and profile."""

    sagent: LocalRuntimeTarget = field(default_factory=LocalRuntimeTarget)
    """Local Sagent checkout and interpreter."""

    priml: LocalRuntimeTarget = field(default_factory=LocalRuntimeTarget)
    """Local PriML checkout and interpreter."""

    wesearch: LocalRuntimeTarget = field(default_factory=LocalRuntimeTarget)
    """Local WeSearch checkout and interpreter."""

    trackinizer: MutableMapping[str, LocalRuntimeTarget] = field(
        default_factory=dict[str, LocalRuntimeTarget],
    )
    """Named local Trackinizer checkouts, keyed by evaluation target."""

    values: MutableMapping[str, str] = field(default_factory=dict[str, str])
    """Additional local scalar bindings (keys preserved on load)."""


def load_local_runtime(path: Path) -> LocalRuntimeData:
    """Load operator settings used to launch a campaign on one machine.

    The file is normally gitignored so local paths and host choices do not
    become part of the portable campaign definition.

    Args:
      path: The JSON file.

    Returns:
      data: The local runtime bindings.

    Raises:
      TypeError: If the file's root is not a mapping.

    """
    resolved = path.expanduser().resolve()
    raw = json_loads(resolved.read_bytes())
    if not isinstance(raw, dict):
        raise TypeError(f"local runtime config must be a mapping: {resolved}")
    return from_plain(raw, LocalRuntimeData, allow_imports=False)


__all__ = [
    "LocalKnowOpTarget",
    "LocalRuntimeData",
    "LocalRuntimeTarget",
    "load_local_runtime",
]
