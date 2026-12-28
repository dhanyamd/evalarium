"""Trackinizer graph, restore, export, and local deployment declared by an evaluation."""

from __future__ import annotations

from dataclasses import field
from pathlib import Path
from typing import Self, override

from configgle import Fig, Makeable

from evalarium.experimental.gabriel.shared.runtime.definition.trackinizer_deployment import (
    TrackinizerDeployment,
)
from evalarium.experimental.gabriel.shared.runtime.definition.trackinizer_graph import (
    TrackinizerGraph,
)


class Trackinizer:
    """Graph destination, restore, export, readiness, and local deployment."""

    class Config(Fig["Trackinizer"]):
        graph: Makeable[TrackinizerGraph] | None = None
        """Optional Trackinizer graph destination owned by this evaluation."""

        trax_environment_unset: tuple[str, ...] = ()
        """Environment variable names cleared before running trax."""

        readiness_kind: str = ""
        """Optional entity kind checked by the readiness gate."""

        readiness_min_rows: int = 0
        """Minimum row count required for the readiness gate to pass."""

        initial_export: Path | None = None
        """Optional immutable graph export restored before server start."""

        final_export: bool = False
        """Whether to export the final graph after execution completes."""

        adapter_factory: Makeable[object] | None = None
        """Optional Trackinizer adapter. None builds the default adapter."""

        deployment: TrackinizerDeployment.Config = field(
            default_factory=TrackinizerDeployment.Config,
        )
        """Local Trackinizer process placement for this evaluation."""

        @override
        def finalize(self) -> Self:
            finalized = super().finalize()
            graph = self.graph
            if (
                self.initial_export is not None
                and isinstance(graph, TrackinizerGraph.Config)
                and "trackinizer.logical_restore.v1" not in graph.capabilities
            ):
                graph.capabilities = (
                    *graph.capabilities,
                    "trackinizer.logical_restore.v1",
                )
            return finalized

    def __init__(self, config: Config) -> None:
        if config.readiness_min_rows < 0:
            raise ValueError(
                "readiness_min_rows must not be negative",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        if any(not item or "=" in item for item in config.trax_environment_unset):
            raise ValueError(
                "Trackinizer trax environment names must be non-empty names",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        if config.readiness_kind and not config.readiness_kind.strip():
            raise ValueError(
                "Trackinizer readiness_kind must not be empty",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        self.config = config
        self.graph = config.graph.make() if config.graph is not None else None
        self.trax_environment_unset = config.trax_environment_unset
        self.readiness_kind = config.readiness_kind
        self.readiness_min_rows = config.readiness_min_rows
        self.initial_export = config.initial_export
        self.final_export = config.final_export
        self.adapter_factory = config.adapter_factory
        self.deployment = config.deployment.make()


__all__ = ["Trackinizer"]
