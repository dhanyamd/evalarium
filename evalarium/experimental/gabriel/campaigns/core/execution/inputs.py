"""Campaign input recipe files used by launch, hashing, and prompt text."""

from __future__ import annotations

from typing import TYPE_CHECKING

from treekle import json_loads


if TYPE_CHECKING:
    from pathlib import Path


def list_campaign_input_recipe_files(manifest: Path | None) -> tuple[Path, ...]:
    """Return the campaign input manifest and local files it names.

    Args:
      manifest: ``Campaign.Config.input_manifest``, or ``None`` when unset.

    Returns:
      paths: The manifest, then each existing local ``acquisition`` file named
        by its ``inputs`` entries. Empty when the manifest is missing.

    """
    if manifest is None or not manifest.is_file():
        return ()
    paths = [manifest]
    try:
        document = json_loads(manifest.read_bytes())
    except (OSError, ValueError):
        return (manifest,)
    if not isinstance(document, dict):
        return (manifest,)
    raw_inputs = document.get("inputs", [])
    if isinstance(raw_inputs, dict):
        entries: tuple[object, ...] = tuple(raw_inputs.values())
    elif isinstance(raw_inputs, list):
        entries = tuple(raw_inputs)
    else:
        return (manifest,)
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        acquisition = entry.get("acquisition")
        if not isinstance(acquisition, str):
            continue
        candidate = (manifest.parent / acquisition).resolve()
        if candidate.is_file():
            paths.append(candidate)
    return tuple(dict.fromkeys(paths))


def read_campaign_input_recipe(manifest: Path | None) -> str:
    """Return the campaign input recipe files as prompt text.

    Args:
      manifest: ``Campaign.Config.input_manifest``, or ``None`` when unset.

    Returns:
      text: Each readable recipe file, headed by its path. Empty when
        there is no usable manifest.

    """
    paths = list_campaign_input_recipe_files(manifest)
    if not paths:
        return ""
    chunks: list[str] = []
    for path in dict.fromkeys(paths):
        try:
            chunks.append(f"# {path}\n{path.read_bytes().decode().strip()}")
        except OSError:
            continue
    return "\n\n".join(chunks)


__all__ = ["list_campaign_input_recipe_files", "read_campaign_input_recipe"]
