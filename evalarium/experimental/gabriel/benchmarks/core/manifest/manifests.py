"""Validation that is specific to benchmark package declarations."""

from __future__ import annotations

from typing import TYPE_CHECKING

from treekle import json_loads

from evalarium.experimental.gabriel.benchmarks.core.manifest.loaders import (
    load_case_manifest,
    load_provenance_manifest,
)


if TYPE_CHECKING:
    from pathlib import Path

    from evalarium.experimental.gabriel.benchmarks.core.manifest.facts import (
        ResolvedBenchmark,
    )


def validate_case_lineage(benchmark_path: Path, benchmark: ResolvedBenchmark) -> None:
    """Ensure every declared case-manifest provenance reference resolves.

    Args:
      benchmark_path: Benchmark manifest path; relative case manifests of a panel
        with no manifest of its own resolve against its directory.
      benchmark: The loaded benchmark.

    Raises:
      ValueError: If a case manifest cites provenance with no provenance
        registry above it, or cites an id that registry does not declare.

    """
    checked: set[Path] = set()
    for panel in benchmark.panels:
        for reference in panel.case_manifests:
            origin = panel.manifest_path
            base = origin.parent if origin is not None else benchmark_path.parent
            manifest_path = (base / reference).resolve()
            if manifest_path.name != "cases.json" or manifest_path in checked:
                continue
            checked.add(manifest_path)
            case_manifest = load_case_manifest(manifest_path)
            refs = set(case_manifest.provenance_refs)
            refs.update(
                ref
                for source in case_manifest.sources
                for ref in source.provenance_refs
            )
            if not refs:
                continue
            registry_path = _nearest_provenance_manifest(manifest_path.parent)
            if registry_path is None:
                raise ValueError(
                    "case manifest declares provenance but no provenance registry is "
                    f"available above {manifest_path}",
                )
            known = {entry.id for entry in load_provenance_manifest(registry_path)}
            missing = sorted(refs - known)
            if missing:
                raise ValueError(
                    f"case manifest {manifest_path} references unknown provenance: "
                    + ", ".join(missing),
                )


def _nearest_provenance_manifest(start: Path) -> Path | None:
    for directory in (start, *start.parents):
        provenance = directory / "provenance.json"
        if provenance.is_file():
            return provenance
        facts = directory / "topic.json"
        if facts.is_file() and _facts_have_provenance(facts):
            return facts
    return None


def _facts_have_provenance(path: Path) -> bool:
    data = json_loads(path.read_bytes())
    return isinstance(data, dict) and bool(data.get("provenance"))
