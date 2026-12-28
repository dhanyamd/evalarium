import pytest

from evalarium.experimental.gabriel.skills.core.native import (
    NATIVE_SKILLS,
    native_skill,
    required_native_skills,
)


def test_native_skill_returns_the_named_source() -> None:
    skill = native_skill("trax")

    assert skill.owner == "trackinizer"
    assert skill.install_path == "trax/SKILL.md"
    assert set(NATIVE_SKILLS) >= {"trax", "priml", "configgle"}


def test_unknown_native_skill_is_rejected() -> None:
    with pytest.raises(KeyError, match="unknown native skill"):
        native_skill("not-a-skill")


def test_required_native_skills_adds_trax_once_for_kind_skills() -> None:
    names = tuple(
        skill.name
        for skill in required_native_skills(("trax-experiment", "trax", "configgle"))
    )

    assert names == ("trax", "trax-experiment", "configgle")


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
