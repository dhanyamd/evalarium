"""Deterministic descriptions and persistence for campaign artifacts."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import json
import shutil

from evalarium.campaigns.core.evidence.revisions import sha256


if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path


def describe(path: Path, *, root: Path) -> dict[str, Any]:
    """Describe a file or directory with content hashes and relative paths."""
    resolved = path.expanduser().resolve()
    try:
        relative = str(resolved.relative_to(root.resolve()))
    except ValueError:
        relative = str(resolved)
    if resolved.is_file():
        return {
            "path": relative,
            "kind": "file",
            "sha256": sha256(resolved),
            "bytes": resolved.stat().st_size,
        }
    if resolved.is_dir():
        files = [
            describe(child, root=root)
            for child in sorted(resolved.rglob("*"))
            if child.is_file()
        ]
        return {"path": relative, "kind": "directory", "files": files}
    return {"path": relative, "kind": "missing"}


def copy_if_exists(source: Path, destination: Path) -> Path | None:
    """Copy a run artifact without failing when an optional artifact is absent."""
    source = source.expanduser().resolve()
    if not source.exists():
        return None
    destination = destination.expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source.is_dir():
        shutil.copytree(
            source,
            destination,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("*.sock", "*.sock.lock"),
        )
    elif source.is_file():
        shutil.copy2(source, destination)
    else:
        return None
    return destination


def write_json(destination: Path, payload: Mapping[str, Any]) -> Path:
    """Write a stable JSON artifact."""
    destination = destination.expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(dict(payload), indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8",
    )
    return destination


__all__ = ["copy_if_exists", "describe", "write_json"]
