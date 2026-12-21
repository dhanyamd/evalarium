from __future__ import annotations

from typing import TYPE_CHECKING

import json

from evalarium.campaigns.core.evidence.manifests import write_manifest


if TYPE_CHECKING:
    from pathlib import Path


def test_evidence_manifest_hashes_artifacts(tmp_path: Path) -> None:
    artifact = tmp_path / "result.json"
    artifact.write_text('{"score": 1}\n', encoding="utf-8")
    manifest = write_manifest(
        tmp_path / "evidence" / "manifest.json",
        campaign_id="smoke",
        artifacts={"result": artifact},
        metadata={"kind": "test"},
    )
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    assert payload["campaign_id"] == "smoke"
    assert payload["artifacts"]["result"]["kind"] == "file"
    assert payload["artifacts"]["result"]["sha256"]
