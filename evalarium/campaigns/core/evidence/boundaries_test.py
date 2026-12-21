from pathlib import Path

from evalarium.benchmarks.core.definitions import ScorerReference
from evalarium.campaigns.core.evidence import (
    FactoryReference,
    NativeReference,
    RepositoryReference,
    RunReceipt,
)
from evalarium.campaigns.core.evidence.artifacts import describe
from evalarium.campaigns.core.evidence.manifests import copy_if_exists


def test_native_references_are_explicit_and_small() -> None:
    assert NativeReference("priml", "experiment").owner == "priml"
    assert isinstance(RepositoryReference("sagent", "checkout"), NativeReference)
    assert FactoryReference("priml", "module:factory").name == "module:factory"
    assert ScorerReference("wesearch", "retrieval").owner == "wesearch"


def test_receipt_is_execution_record_not_comparison() -> None:
    receipt = RunReceipt(
        campaign_id="craftax-v1",
        run_id="run-001",
        status="complete",
        native_revisions={"priml": "abc"},
        input_digests={"prompt": "def"},
    )
    assert receipt.as_dict()["schema"] == "rekursiv.run_receipt.v1"
    assert "failure_reason" in receipt.as_dict()


def test_artifacts_have_one_canonical_implementation(tmp_path: Path) -> None:
    source = tmp_path / "artifact.txt"
    source.write_text("hello\n")
    description = describe(source, root=tmp_path)
    assert description["kind"] == "file"
    assert copy_if_exists(source, tmp_path / "copy.txt") is not None
