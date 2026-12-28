"""Configgle definitions for reusable prompts and prompt blocks."""

from __future__ import annotations

from collections.abc import MutableMapping
from dataclasses import field
from pathlib import Path

from configgle import Fig, Makeable


class PromptBlock:
    """One markdown source inside a prompt."""

    class Config(Fig["PromptBlock"]):
        path: Path | None = None
        """Path to the markdown source file for this prompt block."""

        separator_before: str = "\n\n"
        """Separator inserted before this block when rendering."""

    def __init__(self, config: Config) -> None:
        if config.path is None:
            raise ValueError(
                "prompt block path must be set",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        self.path = config.path
        self.separator_before = config.separator_before


class Prompt:
    """One ordered prompt made from named, reusable blocks.

    ``Prompt`` is the generic prompt value used by campaigns and evaluations.
    Blocks render in mapping insertion order. The prompt does not assign
    meaning to a block name or provide concrete research instructions.
    """

    class Config(Fig["Prompt"]):
        blocks: MutableMapping[str, Path | Makeable[PromptBlock]] = field(
            default_factory=dict[str, Path | Makeable[PromptBlock]],
        )
        """Named prompt blocks. A path uses the default separator."""

    def __init__(self, config: Config) -> None:
        self.blocks = tuple(_prompt_block(block) for block in config.blocks.values())


def _prompt_block(block: Path | Makeable[PromptBlock]) -> PromptBlock:
    """Build one runtime prompt block from a path or typed config."""
    if isinstance(block, Path):
        config = PromptBlock.Config()
        config.path = block
        return config.make()
    return block.make()


__all__ = ["Prompt", "PromptBlock"]
