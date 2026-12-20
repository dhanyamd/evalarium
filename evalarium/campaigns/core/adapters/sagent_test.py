import pytest

from evalarium.campaigns.core.adapters.sagent import tool_args


def test_tool_args_uses_one_native_option_for_all_tools() -> None:
    assert tool_args(("Read", "Bash", "AgentSpawn")) == (
        "--tools",
        "Read",
        "Bash",
        "AgentSpawn",
    )


@pytest.mark.parametrize("tools", [(), ("",), ("Read", "")])
def test_tool_args_rejects_invalid_tool_sets(tools) -> None:
    with pytest.raises(ValueError, match="at least one"):
        tool_args(tools)
