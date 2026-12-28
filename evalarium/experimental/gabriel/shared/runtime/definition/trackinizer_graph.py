"""Trackinizer graph destinations."""

from __future__ import annotations

from typing import TYPE_CHECKING, Self, override

import shlex

from configgle import Fig

from evalarium.lib.userdirs import relocated_base_dir_variables


if TYPE_CHECKING:
    from pathlib import Path


class TrackinizerGraph:
    """One Trackinizer graph destination used by an evaluation."""

    class Config(Fig["TrackinizerGraph"]):
        name: str = ""
        """Logical target identifier (e.g. 'baseline', 'systemone')."""

        profile: str = ""
        """Named trax profile. Empty uses ``name``."""

        graph: str = ""
        """Durable graph identifier. Empty uses ``name``."""

        auth_mode: str = ""
        """Authentication mode expected by the target server. Empty uses ``no-auth``."""

        database_args: tuple[str, ...] = ()
        """Database engine flags; launch fills a local datadir when needed."""

        revision: str | None = None
        """Pinned Trackinizer git revision."""

        capabilities: tuple[str, ...] = ()
        """Declared native Trackinizer lifecycle capabilities. Empty uses the lifecycle capability."""

        service_key_name: str = ""
        """Optional service key name for authenticated targets."""

        @override
        def finalize(self) -> Self:
            if not self.profile:
                self.profile = self.name
            if not self.graph:
                self.graph = self.name
            if not self.auth_mode:
                self.auth_mode = "no-auth"
            if not self.capabilities:
                self.capabilities = ("trackinizer.environment_lifecycle.v1",)
            return super().finalize()

    def __init__(self, config: Config) -> None:
        if not config.name.strip():
            raise ValueError(
                "Trackinizer target name must not be empty",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        if config.revision is not None and not config.revision.strip():
            raise ValueError(
                "Trackinizer revision must not be empty",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        if config.auth_mode not in {"", "authenticated", "no-auth"}:
            raise ValueError(
                "Trackinizer auth_mode must be 'authenticated' or 'no-auth'",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        self.config = config
        self.name = config.name
        self.profile = config.profile
        self.graph = config.graph
        self.auth_mode = config.auth_mode
        self.database_args = config.database_args
        self.revision = config.revision
        self.capabilities = config.capabilities
        self.service_key_name = config.service_key_name
        self.url = ""
        self.trax_environment_unset: tuple[str, ...] = ()
        self.readiness_kind = ""
        self.readiness_min_rows = 0
        self.command: tuple[str, ...] = ("trackinizer",)
        self.trax_command: tuple[str, ...] = ()
        self.repository: Path | None = None
        self.allow_dirty = False
        self.home: Path | None = None
        self.service_key_dir: Path | None = None

    def trax_invocation(self) -> str:
        """Return a shell-safe command for the selected native ``trax`` client.

        Returns:
          command: ``env`` clearing the unset variables and setting
            ``execution_environment``, then the trax command.

        """
        command = self.trax_command or self.command or ("trax",)
        unset = [arg for name in self.trax_environment_unset for arg in ("-u", name)]
        assignments = [
            f"{name}={value}" for name, value in self.execution_environment().items()
        ]
        return shlex.join(["env", *unset, *assignments, *command])

    def identity(self) -> tuple[object, ...]:
        """Return the durable identity used to distinguish graph targets.

        Returns:
          identity: The database arguments, profile, graph, and auth mode.

        """
        return (self.database_args, self.profile, self.graph, self.auth_mode)

    def endpoint_url(self) -> str:
        """Expose the resolved target endpoint URL.

        Returns:
          url: The server's URL; empty when unset.

        """
        return self.url

    def execution_context(self) -> dict[str, str]:
        """Return target values for instructions and receipts.

        Returns:
          context: Each set target value under a human-readable label, and the
            trax invocation.

        """
        values: dict[str, str] = {}
        if self.repository is not None:
            values["Trackinizer source"] = str(self.repository)
        if self.profile:
            values["active graph profile"] = self.profile
        if self.url:
            values["Trackinizer URL"] = self.url
        if self.graph:
            values["graph target"] = self.graph
        if self.auth_mode:
            values["Trackinizer auth mode"] = self.auth_mode
        if self.home is not None:
            values["Trackinizer home"] = str(self.home)
        if self.readiness_kind:
            values["Trackinizer readiness probe"] = (
                f"{self.readiness_kind} >= {self.readiness_min_rows} rows"
            )
        values["Trax executable"] = self.trax_invocation()
        return values

    def execution_environment(self) -> dict[str, str]:
        """Return the selected target's non-secret client environment.

        Returns:
          environment: The config directory under ``home``, and the URL,
            profile, graph, and service key file, each when set.

        """
        values = (
            {}
            if self.home is None
            else relocated_base_dir_variables(self.home, bases=("config",))
        )
        if self.url:
            values["TRACKINIZER_URL"] = self.url
        if self.profile:
            values["TRACKINIZER_PROFILE"] = self.profile
        if self.graph:
            values["TRACKINIZER_GRAPH"] = self.graph
        if self.service_key_dir is not None and self.service_key_name:
            values["TRACKINIZER_TOKEN_FILE"] = str(
                self.service_key_dir / self.service_key_name,
            )
        return values

    def secret_execution_environment(self) -> dict[str, str]:
        """Return secrets needed to connect a native worker, without logging them.

        Returns:
          environment: ``TRACKINIZER_TOKEN`` from the service key, if one is set.

        Raises:
          RuntimeError: If the set service key is missing or empty.

        """
        if self.service_key_dir is None or not self.service_key_name:
            return {}
        path = self.service_key_dir / self.service_key_name
        if not path.is_file():
            raise RuntimeError(f"Trackinizer service key was not created: {path}")
        token = path.read_bytes().decode().strip()
        if not token:
            raise RuntimeError(f"Trackinizer service key is empty: {path}")
        return {"TRACKINIZER_TOKEN": token}


__all__ = ["TrackinizerGraph"]
