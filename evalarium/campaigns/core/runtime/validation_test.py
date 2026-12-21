from pathlib import Path

from evalarium.validation.repository import validate_repository


ROOT = Path(__file__).resolve().parents[4]


def test_repository_validation_discovers_only_active_package_roots() -> None:
    results = validate_repository(ROOT)
    assert {item.kind for item in results} >= {
        "campaign_config",
        "benchmark_config",
        "eval_config",
        "benchmark",
    }
    assert all(item.valid for item in results)
    assert all("_archive" not in Path(item.path).parts for item in results)
