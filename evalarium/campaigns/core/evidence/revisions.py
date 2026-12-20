"""Source and artifact revision identity."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import hashlib
import subprocess


if TYPE_CHECKING:
    from pathlib import Path


def sha256(path: Path) -> str:
    """Return the SHA-256 digest of one file."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_revision(path: Path) -> str | None:
    """Return a checkout's HEAD, or ``None`` for a non-Git path."""
    try:
        result = subprocess.run(  # noqa: S603 -- fixed git argv
            ["git", "-C", str(path), "rev-parse", "HEAD"],  # noqa: S607 -- standard git on PATH
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return result.stdout.strip() or None


def git_state(path: Path) -> dict[str, Any] | None:
    """Describe a checkout, including uncommitted tracked and untracked content."""
    root = path.expanduser().resolve()
    try:
        head = subprocess.run(  # noqa: S603 -- fixed git argv
            ["git", "-C", str(root), "rev-parse", "HEAD"],  # noqa: S607 -- standard git on PATH
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        status = subprocess.run(  # noqa: S603 -- fixed git argv
            [  # noqa: S607 -- standard git on PATH
                "git",
                "-C",
                str(root),
                "status",
                "--porcelain=v1",
                "--untracked-files=all",
            ],
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        files = subprocess.run(  # noqa: S603 -- fixed git argv
            [  # noqa: S607 -- standard git on PATH
                "git",
                "-C",
                str(root),
                "ls-files",
                "--cached",
                "--others",
                "--exclude-standard",
                "-z",
            ],
            check=True,
            capture_output=True,
        ).stdout.split(b"\0")
        digest = hashlib.sha256()
        file_count = 0
        for raw_name in sorted(item for item in files if item):
            relative = raw_name.decode("utf-8", errors="surrogateescape")
            candidate = root / relative
            if not candidate.is_file():
                continue
            digest.update(raw_name)
            digest.update(b"\0")
            with candidate.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            digest.update(b"\0")
            file_count += 1
    except (OSError, UnicodeError, subprocess.CalledProcessError):
        return None
    return {
        "commit": head or None,
        "dirty": bool(status),
        "status": status.splitlines(),
        "worktree_sha256": digest.hexdigest(),
        "file_count": file_count,
    }


__all__ = ["git_revision", "git_state", "sha256"]
