from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from evalarium.experimental.gabriel.evals.core.execution.trackinizer_phases import (
    run_trackinizer_phases,
    trackinizer_lifecycle,
)


if TYPE_CHECKING:
    from pathlib import Path

    from treekle import PlainTree


class Adapter:
    def __init__(self) -> None:
        self.calls: list[tuple[str, Path | None]] = []

    def preflight(self, *, evidence_dir: Path | None = None) -> dict[str, PlainTree]:
        self.calls.append(("preflight", evidence_dir))
        return {"ok": True}

    def prepare(self, *, evidence_dir: Path | None = None) -> None:
        self.calls.append(("prepare", evidence_dir))

    def inspect(self, *, evidence_dir: Path | None = None) -> str:
        del evidence_dir
        return "not a mapping"

    restore = "not callable"


def test_trackinizer_lifecycle_includes_restore_for_an_initial_export(
    tmp_path: Path,
) -> None:
    assert trackinizer_lifecycle(initial_export=None) == (
        ("preflight", "prepare"),
        ("inspect", "collect_artifacts"),
    )
    assert trackinizer_lifecycle(initial_export=tmp_path / "seed.jsonl") == (
        ("preflight", "prepare", "restore"),
        ("inspect", "collect_artifacts"),
    )


def test_requested_phases_run_in_order(tmp_path: Path) -> None:
    adapter = Adapter()
    evidence_dir = tmp_path / "run" / "ev"

    evidence = run_trackinizer_phases(
        adapter,
        ("prepare", "preflight"),
        evidence_dir=evidence_dir,
    )
    again = run_trackinizer_phases(adapter, ("preflight",), evidence_dir=evidence_dir)

    assert evidence == {"preflight": {"ok": True}}
    assert again == evidence
    assert adapter.calls == [
        ("prepare", evidence_dir),
        ("preflight", evidence_dir),
        ("preflight", evidence_dir),
    ]
    assert evidence_dir.is_dir()


def test_no_phases_need_no_adapter() -> None:
    assert run_trackinizer_phases(None, ()) == {}


def test_phases_run_without_an_evidence_dir() -> None:
    adapter = Adapter()

    assert run_trackinizer_phases(adapter, ("preflight",)) == {
        "preflight": {"ok": True},
    }
    assert adapter.calls == [("preflight", None)]


@pytest.mark.parametrize(
    ("adapter", "phases", "error", "message"),
    [
        (Adapter(), ("teardown", "x"), ValueError, "phases: teardown, x"),
        (None, ("prepare",), ValueError, "require a trackinizer adapter"),
        (Adapter(), ("collect_artifacts",), TypeError, "'collect_artifacts'"),
        (Adapter(), ("restore",), TypeError, "'restore'"),
        (Adapter(), ("inspect",), TypeError, "not a mapping|expected"),
    ],
)
def test_bad_phases_are_refused(
    adapter: Adapter | None,
    phases: tuple[str, ...],
    error: type[Exception],
    message: str,
) -> None:
    with pytest.raises(error, match=message):
        run_trackinizer_phases(adapter, phases)


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
