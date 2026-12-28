from __future__ import annotations

from pathlib import Path
from typing import cast

import sys

import pytest

from evalarium.experimental.gabriel.benchmarks.catalog.wesearch.shared.data import (
    _available_memory_bytes,
    data_root,
    ensure_wesearch_on_path,
    find_asset,
    iter_jsonl,
    require_memory_headroom,
)


def test_the_data_root_variable_wins(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("REKURSIV_DATA_DIR", str(tmp_path))

    assert (
        data_root("web_knowledge_access")
        == (tmp_path / "wesearch" / "web_knowledge_access").resolve()
    )


@pytest.mark.parametrize("value", ["", None])
def test_the_data_root_defaults_to_the_user_cache(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    value: str | None,
) -> None:
    monkeypatch.setattr(
        "evalarium.experimental.gabriel.benchmarks.catalog.wesearch.shared.data.cache_dir",
        lambda: tmp_path,
    )
    if value is None:
        monkeypatch.delenv("REKURSIV_DATA_DIR", raising=False)
    else:
        monkeypatch.setenv("REKURSIV_DATA_DIR", value)

    assert (
        data_root("agentic_research")
        == (
            tmp_path / "rekursiv-ai" / "evalarium" / "wesearch" / "agentic_research"
        ).resolve()
    )


def test_the_same_checkout_stays_loaded(tmp_path: Path) -> None:
    checkout = _wesearch_checkout(tmp_path / "same", "same")
    previous_path = list(sys.path)
    previous = {
        name: module
        for name, module in sys.modules.items()
        if name == "wesearch" or name.startswith("wesearch.")
    }
    try:
        assert ensure_wesearch_on_path(checkout) == checkout.resolve()
        assert _wesearch_marker() == "same"
        sys.path.append(str(checkout.resolve()))
        assert ensure_wesearch_on_path(checkout) == checkout.resolve()
        assert _wesearch_marker() == "same"
        assert sys.path[0] == str(checkout.resolve())
    finally:
        sys.path[:] = previous_path
        for name in [
            module
            for module in sys.modules
            if module == "wesearch" or module.startswith("wesearch.")
        ]:
            del sys.modules[name]
        sys.modules.update(previous)


def test_a_later_checkout_replaces_the_imported_wesearch(tmp_path: Path) -> None:
    first = _wesearch_checkout(tmp_path / "first", "one")
    second = _wesearch_checkout(tmp_path / "second", "two")
    previous = {
        name: module
        for name, module in sys.modules.items()
        if name == "wesearch" or name.startswith("wesearch.")
    }
    try:
        assert ensure_wesearch_on_path(first) == first.resolve()
        assert _wesearch_marker() == "one"

        assert ensure_wesearch_on_path(second) == second.resolve()
        assert _wesearch_marker() == "two"
    finally:
        for name in [
            module
            for module in sys.modules
            if module == "wesearch" or module.startswith("wesearch.")
        ]:
            del sys.modules[name]
        sys.modules.update(previous)


def test_find_asset_returns_an_existing_file(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("REKURSIV_DATA_DIR", str(tmp_path))
    asset = tmp_path / "wesearch" / "web_knowledge_access" / "gold.jsonl"
    asset.parent.mkdir(parents=True)
    asset.write_text("{}\n", encoding="utf-8")

    assert find_asset("web_knowledge_access", "gold.jsonl") == asset
    assert find_asset("web_knowledge_access", "missing.jsonl") is None


def test_an_explicit_missing_checkout_is_ignored(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("WESEARCH_REPO", raising=False)
    assert ensure_wesearch_on_path(tmp_path / "missing") is None
    assert ensure_wesearch_on_path("XXXX") is None


def test_wesearch_repo_is_preferred_over_the_home_checkout(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    checkout = _wesearch_checkout(tmp_path / "explicit", "env")
    monkeypatch.setenv("WESEARCH_REPO", f"  {checkout}  ")
    previous = {
        name: module
        for name, module in sys.modules.items()
        if name == "wesearch" or name.startswith("wesearch.")
    }
    try:
        assert ensure_wesearch_on_path() == checkout.resolve()
        assert _wesearch_marker() == "env"
    finally:
        for name in [
            module
            for module in sys.modules
            if module == "wesearch" or module.startswith("wesearch.")
        ]:
            del sys.modules[name]
        sys.modules.update(previous)


def test_unset_wesearch_repo_uses_the_home_checkout(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.delenv("WESEARCH_REPO", raising=False)
    checkout = _wesearch_checkout(
        tmp_path / "rekursiv" / "rekursiv_repos" / "wesearch",
        "home",
    )
    monkeypatch.setattr(
        "evalarium.experimental.gabriel.benchmarks.catalog.wesearch.shared.data.pwd.getpwuid",
        _home(tmp_path),
    )
    previous = {
        name: module
        for name, module in sys.modules.items()
        if name == "wesearch" or name.startswith("wesearch.")
    }
    try:
        assert ensure_wesearch_on_path() == checkout.resolve()
        assert _wesearch_marker() == "home"
    finally:
        for name in [
            module
            for module in sys.modules
            if module == "wesearch" or module.startswith("wesearch.")
        ]:
            del sys.modules[name]
        sys.modules.update(previous)


def test_a_missing_env_checkout_falls_through_to_home(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("WESEARCH_REPO", str(tmp_path / "missing"))
    checkout = _wesearch_checkout(
        tmp_path / "rekursiv" / "rekursiv_repos" / "wesearch",
        "fallback",
    )
    monkeypatch.setattr(
        "evalarium.experimental.gabriel.benchmarks.catalog.wesearch.shared.data.pwd.getpwuid",
        _home(tmp_path),
    )
    previous = {
        name: module
        for name, module in sys.modules.items()
        if name == "wesearch" or name.startswith("wesearch.")
    }
    try:
        assert ensure_wesearch_on_path() == checkout.resolve()
    finally:
        for name in [
            module
            for module in sys.modules
            if module == "wesearch" or module.startswith("wesearch.")
        ]:
            del sys.modules[name]
        sys.modules.update(previous)


def test_unset_wesearch_repo_ignores_a_cwd_directory(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.delenv("WESEARCH_REPO", raising=False)
    monkeypatch.chdir(tmp_path)
    _wesearch_checkout(tmp_path / "XXXX", "cwd")
    monkeypatch.setattr(
        "evalarium.experimental.gabriel.benchmarks.catalog.wesearch.shared.data.pwd.getpwuid",
        _home(tmp_path / "missing-home"),
    )

    assert ensure_wesearch_on_path() is None


def test_missing_wesearch_candidates_return_none(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.delenv("WESEARCH_REPO", raising=False)
    monkeypatch.setattr(
        "evalarium.experimental.gabriel.benchmarks.catalog.wesearch.shared.data.pwd.getpwuid",
        _home(tmp_path),
    )

    assert ensure_wesearch_on_path() is None


def test_iter_jsonl_skips_blank_lines_and_non_objects(tmp_path: Path) -> None:
    path = tmp_path / "rows.jsonl"
    path.write_text('\n{"a": 1}\n[1]\n{"b": 2}\n', encoding="utf-8")

    assert list(iter_jsonl(path)) == [{"a": 1}, {"b": 2}]


def test_available_memory_reads_meminfo_or_sysconf(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    assert _available_memory_bytes() > 0
    require_memory_headroom()

    meminfo = tmp_path / "meminfo"
    meminfo.write_text("MemTotal: 8 kB\n", encoding="utf-8")

    def meminfo_without_available(value: object) -> Path:
        if value == "/proc/meminfo":
            return meminfo
        return Path(str(value))

    monkeypatch.setattr(
        "evalarium.experimental.gabriel.benchmarks.catalog.wesearch.shared.data.Path",
        meminfo_without_available,
    )
    assert _available_memory_bytes() > 0

    missing = tmp_path / "missing-meminfo"

    def missing_meminfo(value: object) -> Path:
        if value == "/proc/meminfo":
            return missing
        return Path(str(value))

    monkeypatch.setattr(
        "evalarium.experimental.gabriel.benchmarks.catalog.wesearch.shared.data.Path",
        missing_meminfo,
    )
    assert _available_memory_bytes() > 0


def test_memory_headroom_refuses_when_available_memory_is_low(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "evalarium.experimental.gabriel.benchmarks.catalog.wesearch.shared.data._available_memory_bytes",
        lambda: 1,
    )

    with pytest.raises(MemoryError, match="refusing heavy WeSearch work"):
        require_memory_headroom()


def test_a_checkout_venv_is_prepended(tmp_path: Path) -> None:
    checkout = _wesearch_checkout(tmp_path / "venv-checkout", "venv")
    site = checkout / ".venv" / "lib" / "python3.14" / "site-packages"
    site.mkdir(parents=True)
    previous_path = list(sys.path)
    previous = {
        name: module
        for name, module in sys.modules.items()
        if name == "wesearch" or name.startswith("wesearch.")
    }
    try:
        assert ensure_wesearch_on_path(checkout) == checkout.resolve()
        assert str(site) in sys.path
    finally:
        sys.path[:] = previous_path
        for name in [
            module
            for module in sys.modules
            if module == "wesearch" or module.startswith("wesearch.")
        ]:
            del sys.modules[name]
        sys.modules.update(previous)


class _Home:
    def __init__(self, pw_dir: str) -> None:
        self.pw_dir = pw_dir


def _home(root: Path) -> object:
    home = _Home(str(root))

    def getpwuid(uid: int) -> _Home:
        del uid
        return home

    return getpwuid


def _wesearch_marker() -> str:
    module = cast(object, __import__("wesearch"))
    marker = cast(object, getattr(module, "MARKER", None))
    assert isinstance(marker, str)
    return marker


def _wesearch_checkout(root: Path, marker: str) -> Path:
    package = root / "wesearch"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text(f"MARKER = {marker!r}\n", encoding="utf-8")
    return root


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
