"""Local Trackinizer process placement declared by an evaluation."""

from __future__ import annotations

from configgle import Fig


class TrackinizerDeployment:
    """Bind URL, start-vs-attach, and per-run datadir isolation."""

    class Config(Fig["TrackinizerDeployment"]):
        url: str = ""
        """HTTP endpoint URL this deployment binds or attaches to."""

        start_server: bool = False
        """Whether this deployment owns server startup and shutdown."""

        isolate_datadir_per_run: bool = False
        """Whether each run receives a dedicated database directory."""

    def __init__(self, config: Config) -> None:
        self.config = config
        self.url = config.url
        self.start_server = config.start_server
        self.isolate_datadir_per_run = config.isolate_datadir_per_run


__all__ = ["TrackinizerDeployment"]
