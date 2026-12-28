from pathlib import Path

from evalarium.experimental.gabriel.shared.lib.files import sha256, write_json


def test_sha256_hashes_file_bytes(tmp_path: Path) -> None:
    path = tmp_path / "payload.txt"
    path.write_bytes(b"abc")

    assert sha256(path) == (
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )


def test_write_json_creates_parent_directories(tmp_path: Path) -> None:
    destination = tmp_path / "nested" / "out.json"

    written = write_json(destination, {"b": 2, "a": 1})

    assert written == destination.resolve()
    assert destination.read_text(encoding="utf-8") == '{\n  "a": 1,\n  "b": 2\n}\n'


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
