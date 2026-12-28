"""Tests for the generic prompt definitions."""

from pathlib import Path

import pytest

from evalarium.experimental.gabriel.shared.prompts.definition.prompt import (
    Prompt,
    PromptBlock,
)


def test_prompt_uses_named_blocks_in_mapping_order(tmp_path: Path) -> None:
    first = tmp_path / "first.md"
    second = tmp_path / "second.md"
    config = Prompt.Config()
    config.blocks["first"] = first
    config.blocks["second"] = second

    prompt = config.make()

    assert [block.path for block in prompt.blocks] == [first, second]
    assert [block.separator_before for block in prompt.blocks] == ["\n\n", "\n\n"]


def test_prompt_keeps_a_custom_separator(tmp_path: Path) -> None:
    path = tmp_path / "role.md"
    block = PromptBlock.Config()
    block.path = path
    block.separator_before = "\n"
    config = Prompt.Config()
    config.blocks["role"] = block

    prompt = config.make()

    assert prompt.blocks[0].path == path
    assert prompt.blocks[0].separator_before == "\n"


def test_prompt_block_requires_a_path() -> None:
    with pytest.raises(ValueError, match="path must be set"):
        PromptBlock.Config().make()


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
