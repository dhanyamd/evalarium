from pathlib import Path

import pytest

from evalarium.campaigns.core import InputRef, verify_input


def test_input_digest_is_verified(tmp_path: Path) -> None:
    path = tmp_path / "fixture.txt"
    path.write_text("fixture\n")
    digest = verify_input(InputRef("fixture", "file", str(path)))
    assert len(digest) == 64


def test_input_digest_mismatch_fails(tmp_path: Path) -> None:
    path = tmp_path / "fixture.txt"
    path.write_text("fixture\n")
    with pytest.raises(ValueError, match="digest mismatch"):
        verify_input(InputRef("fixture", "file", str(path), digest="0" * 64))
