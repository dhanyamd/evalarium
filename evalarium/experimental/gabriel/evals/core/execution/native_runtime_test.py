from __future__ import annotations

from typing import TYPE_CHECKING

import subprocess

import pytest

from evalarium.experimental.gabriel.evals.core.execution.native_runtime import (
    checkout_revision,
    git_output,
    require_capabilities,
)


if TYPE_CHECKING:
    from pathlib import Path


def _git(root: Path, *args: str) -> str:
    return (
        git_output(root, "-c", "user.name=t", "-c", "user.email=t@t", *args)
        .decode()
        .strip()
    )


@pytest.fixture
def checkout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    root = tmp_path / "repo"
    root.mkdir()
    (root / "pkg.py").write_text("")
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "init")
    return root


def test_missing_capabilities_are_listed() -> None:
    require_capabilities(("a", "b"), ["a"], owner="KnowOp")
    with pytest.raises(RuntimeError, match=r"KnowOp runtime is missing .*: c, d"):
        require_capabilities({"a"}, ("d", "a", "c"), owner="KnowOp")


def test_git_output_reads_head(checkout: Path) -> None:
    assert git_output(checkout, "rev-parse", "HEAD").decode().strip() == _git(
        checkout,
        "rev-parse",
        "HEAD",
    )


def test_git_output_fails_outside_a_checkout(tmp_path: Path) -> None:
    with pytest.raises(subprocess.CalledProcessError):
        git_output(tmp_path, "rev-parse", "HEAD")


def test_checkout_revision_reads_head(checkout: Path) -> None:
    assert checkout_revision(checkout) == _git(checkout, "rev-parse", "HEAD")


def test_checkout_revision_is_empty_outside_git(tmp_path: Path) -> None:
    assert checkout_revision(tmp_path) is None


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
