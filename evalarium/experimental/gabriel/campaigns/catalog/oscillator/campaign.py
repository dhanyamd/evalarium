"""Reusable Oscillator campaign definition built with Configgle."""

from __future__ import annotations

from pathlib import Path
from typing import Final

from evalarium.experimental.gabriel.campaigns.core.definition import Campaign
from evalarium.experimental.gabriel.shared.prompts import Prompt


_CWD: Final[Path] = Path(__file__).resolve().parent

_CAMPAIGN_DIR: Final[Path] = _CWD


def oscillator() -> Campaign.Config:
    """Return the canonical Oscillator objective campaign configuration."""
    campaign = Campaign.Config()
    campaign.name = "oscillator"
    prompt = campaign.prompt = Prompt.Config()
    prompt.blocks["campaign"] = _CAMPAIGN_DIR / "prompts" / "campaign.md"
    return campaign


__all__ = ["oscillator"]
