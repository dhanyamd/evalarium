"""Configgle campaign definition."""

from __future__ import annotations

from pathlib import Path

from configgle import Fig, Makeable

from evalarium.experimental.gabriel.shared.prompts import Prompt


class Campaign:
    """Reusable autonomous research campaign definition."""

    class Config(Fig["Campaign"]):
        name: str = ""
        """Unique campaign identifier."""

        prompt: Makeable[Prompt] | None = None
        """The campaign's ordered prompt blocks."""

        skills: tuple[Path, ...] = ()
        """Paths to campaign-owned SKILL.md operating instructions."""

        input_manifest: Path | None = None
        """Path to the campaign-wide input contract shared by its runs."""

    def __init__(self, config: Config) -> None:
        if not config.name.strip():
            raise ValueError(
                "campaign name must not be empty",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        self.config = config
        self.name = config.name
        self.prompt = config.prompt.make() if config.prompt is not None else None
        self.skills = tuple(config.skills)
        self.input_manifest = config.input_manifest


__all__ = ["Campaign"]
