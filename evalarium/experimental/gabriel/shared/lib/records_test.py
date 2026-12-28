from dataclasses import dataclass

from evalarium.experimental.gabriel.shared.lib.records import plain_dict


@dataclass(frozen=True, slots=True, kw_only=True)
class _Sample:
    name: str
    count: int


def test_plain_dict_roundtrips_a_dataclass() -> None:
    assert plain_dict(_Sample(name="n", count=2)) == {"name": "n", "count": 2}


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
