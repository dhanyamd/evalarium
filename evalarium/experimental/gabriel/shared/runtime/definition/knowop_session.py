"""KnowOp session placement and lifecycle settings."""

from __future__ import annotations

from collections.abc import MutableMapping
from dataclasses import field

from configgle import Fig


class KnowOpSession:
    """KnowOp session placement and lifecycle policy."""

    class Config(Fig["KnowOpSession"]):
        profile: str = ""
        """KnowOp profile name (e.g. 'alpha.knowop.ai')."""

        session_environment: MutableMapping[str, str] = field(
            default_factory=dict[str, str],
        )
        """Explicit non-secret variables passed to the remote session."""

        connection_check: bool = False
        """Whether to verify the approved KnowOp host before submission."""

    def __init__(self, config: Config) -> None:
        self.config = config
        self.profile = config.profile
        self.session_environment = dict(config.session_environment)
        self.connection_check = config.connection_check
        self.host = ""
        self.placement = ""
        self.remote_cwd = ""
        self.session_environment_mode = "prompt"
        self.shutdown_grace_seconds = 0.0
        self.manage_host = False


__all__ = ["KnowOpSession"]
