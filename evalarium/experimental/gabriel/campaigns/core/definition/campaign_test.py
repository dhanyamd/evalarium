from __future__ import annotations

import pytest

from evalarium.experimental.gabriel.campaigns.core.definition.campaign import Campaign


def _campaign() -> Campaign.Config:
    config = Campaign.Config()
    config.name = "c"
    return config


def test_a_campaign_needs_its_identity() -> None:
    config = _campaign()
    config.name = " "

    with pytest.raises(ValueError, match="name must not be empty"):
        config.make()


def test_a_campaign_keeps_its_config() -> None:
    campaign = _campaign().make()

    assert campaign.name == "c"
    assert campaign.prompt is None
    assert campaign.input_manifest is None


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
