"""Resolve WeSearch assets from the operator cache.

``REKURSIV_DATA_DIR`` selects the shared root when it is set. Otherwise,
downloaded files live under the user cache. Dataset bytes stay outside Git.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import os
import pwd
import sys

from treekle import json_loads

from evalarium.lib.userdirs import cache_dir


if TYPE_CHECKING:
    from collections.abc import Iterator


def data_root(component: str) -> Path:
    """Return the operator-local data directory for one WeSearch component.

    ``REKURSIV_DATA_DIR`` selects the shared root when it is set. Otherwise,
    WeSearch data lives below the user's cache directory.

    Args:
      component: The WeSearch component name.

    Returns:
      path: The resolved component data directory.

    """
    base = os.environ.get("REKURSIV_DATA_DIR")
    root = (
        Path(base).expanduser()
        if base is not None and base
        else cache_dir() / "rekursiv-ai" / "evalarium"
    )
    return (root / "wesearch" / component).resolve()


def find_asset(component: str, *relative: str) -> Path | None:
    """Return a cached asset path, or ``None`` when it is missing."""
    path = data_root(component).joinpath(*relative)
    if path.is_file() or path.is_dir():
        return path
    return None


def ensure_wesearch_on_path(repository: str | Path | None = None) -> Path | None:
    """Put an already-present WeSearch checkout on ``sys.path`` when needed.

    Args:
      repository: An explicit checkout. ``None`` reads ``WESEARCH_REPO``, then
        the default home checkout.

    Returns:
      path: The checkout that was loaded, or ``None`` when none is present.

    """
    if repository is not None and repository != "":
        resolved = Path(repository).expanduser().resolve()
        if not resolved.is_dir():
            return None
        _load_wesearch_checkout(resolved)
        return resolved
    explicit = os.environ.get("WESEARCH_REPO", "").strip()
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    candidates.append(
        Path(pwd.getpwuid(os.getuid()).pw_dir)
        / "rekursiv"
        / "rekursiv_repos"
        / "wesearch",
    )
    for path in candidates:
        resolved = path.resolve()
        if not resolved.is_dir():
            continue
        _load_wesearch_checkout(resolved)
        return resolved
    return None


def iter_jsonl(path: Path) -> Iterator[dict[str, object]]:
    """Yield JSONL objects one line at a time.

    Args:
      path: The JSONL file to read.

    Yields:
      row: One decoded object from a non-empty line.

    """
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                payload = json_loads(line)
                if isinstance(payload, dict):
                    yield dict(payload)


def require_memory_headroom(*, needed_bytes: int = 0) -> None:
    """Refuse heavy work when WSL does not have enough free memory.

    Args:
      needed_bytes: Extra bytes the upcoming work expects to allocate.

    Raises:
      MemoryError: If available memory is below the reserved headroom.

    """
    available = _available_memory_bytes()
    required = needed_bytes + 1536 * 1024 * 1024
    if available < required:
        raise MemoryError(
            "refusing heavy WeSearch work: "
            f"available memory {available} bytes is below required {required} bytes",
        )


def _available_memory_bytes() -> int:
    meminfo = Path("/proc/meminfo")
    if meminfo.is_file():
        for line in meminfo.read_text(encoding="utf-8").splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) * 1024
    page = os.sysconf("SC_PAGE_SIZE")
    available = os.sysconf("SC_AVPHYS_PAGES")
    return page * available


def _load_wesearch_checkout(repository: Path) -> None:
    """Import ``repository`` next, dropping a WeSearch loaded from elsewhere."""
    _unload_other_wesearch(repository)
    _prepend(repository)
    _prepend_venv_packages(repository)


def _unload_other_wesearch(repository: Path) -> None:
    """Drop imported WeSearch modules that did not come from ``repository``."""
    loaded = sys.modules.get("wesearch")
    origin = None if loaded is None else loaded.__file__
    if origin is not None:
        try:
            Path(origin).resolve().relative_to(repository)
        except ValueError:
            pass
        else:
            return
    for name in [
        module
        for module in sys.modules
        if module == "wesearch" or module.startswith("wesearch.")
    ]:
        del sys.modules[name]


def _prepend(path: Path) -> None:
    text = str(path)
    if text in sys.path:
        sys.path.remove(text)
    sys.path.insert(0, text)


def _prepend_venv_packages(repo: Path) -> None:
    lib = repo / ".venv" / "lib"
    if not lib.is_dir():
        return
    for site in sorted(lib.glob("python*/site-packages")):
        _prepend(site)


__all__ = [
    "data_root",
    "ensure_wesearch_on_path",
    "find_asset",
    "iter_jsonl",
    "require_memory_headroom",
]
