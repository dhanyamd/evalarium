from __future__ import annotations

from typing import TYPE_CHECKING

import json

from evalarium.experimental.gabriel.campaigns.core.execution.inputs import (
    list_campaign_input_recipe_files,
    read_campaign_input_recipe,
)


if TYPE_CHECKING:
    from pathlib import Path


def test_recipe_files_include_the_manifest_and_acquisition_files(
    tmp_path: Path,
) -> None:
    manifest = tmp_path / "manifest.json"
    acquisition = tmp_path / "acquisition.json"
    acquisition.write_text("{}", encoding="utf-8")
    manifest.write_text(
        json.dumps({"inputs": {"dataset": {"acquisition": acquisition.name}}}),
        encoding="utf-8",
    )

    assert list_campaign_input_recipe_files(manifest) == (manifest, acquisition)
    assert list_campaign_input_recipe_files(None) == ()
    assert read_campaign_input_recipe(manifest) == (
        f"# {manifest}\n{manifest.read_text(encoding='utf-8').strip()}\n\n"
        f"# {acquisition}\n{{}}"
    )
    assert read_campaign_input_recipe(None) == ""


def test_recipe_files_cover_list_inputs_and_unreadable_manifests(
    tmp_path: Path,
) -> None:
    missing = tmp_path / "missing.json"
    assert list_campaign_input_recipe_files(missing) == ()

    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    assert list_campaign_input_recipe_files(broken) == (broken,)

    listed = tmp_path / "listed.json"
    acquisition = tmp_path / "acq.json"
    acquisition.write_text("acq", encoding="utf-8")
    listed.write_text(
        json.dumps(
            {
                "inputs": [
                    "skip",
                    {"acquisition": 1},
                    {"acquisition": acquisition.name},
                    {"acquisition": "absent.json"},
                ],
            },
        ),
        encoding="utf-8",
    )
    assert list_campaign_input_recipe_files(listed) == (listed, acquisition.resolve())

    other = tmp_path / "other.json"
    other.write_text(json.dumps({"inputs": "nope"}), encoding="utf-8")
    assert list_campaign_input_recipe_files(other) == (other,)

    array_root = tmp_path / "array.json"
    array_root.write_text("[]", encoding="utf-8")
    assert list_campaign_input_recipe_files(array_root) == (array_root,)


def test_unreadable_recipe_files_are_omitted(tmp_path: Path) -> None:
    manifest = tmp_path / "manifest.json"
    manifest.write_text("{}", encoding="utf-8")
    manifest.chmod(0)
    try:
        assert read_campaign_input_recipe(manifest) == ""
    finally:
        manifest.chmod(0o644)


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
