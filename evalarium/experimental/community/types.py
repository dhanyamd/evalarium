"""What a campaign is made of: its agents, and what they share."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from configgle import Fig


if TYPE_CHECKING:
    from asyncio import Task
    from collections.abc import Sequence
    from subprocess import CompletedProcess

    from httpx import Client


__all__ = [
    "Agent",
    "AgentConfig",
    "AgentResources",
    "Budget",
    "Environment",
    "Experiment",
    "ExperimentConfig",
    "Goal",
    "Shell",
    "Switchboard",
]


class AgentConfig(Fig["Agent"]):
    """What every agent's config holds; inherit it in a nested ``Config``."""

    skills: tuple[str, ...] = ()
    """Keys of the campaign skills this agent gets."""

    prompts: tuple[str, ...] = ()
    """Keys of the campaign prompts this agent gets."""

    environment: str = ""
    """Key of the campaign environment this agent works in."""


class Agent(Protocol):
    """A campaign member; the campaign hands it its resources when it runs."""

    async def run(self, name: str, *, resources: AgentResources) -> None:
        """Run to completion as ``name``, the agent's key in the campaign."""
        ...


@dataclass(frozen=True, slots=True, kw_only=True)
class AgentResources:
    """What a campaign gives an agent to work with."""

    skills: Mapping[str, Path | str]
    """What the agent can load on demand, by campaign key."""

    prompts: tuple[Path | str, ...]
    """What the agent is told at the start."""

    environment: Environment
    """Where the agent works; shared by every agent with the same key."""

    switchboard: Switchboard
    """What carries messages between agents."""

    budget: Budget
    """What the campaign may use; the agent charges it for what it uses."""


class Shell(Protocol):
    """Runs commands, as ``subprocess.run`` does."""

    def run(self, args: Sequence[str]) -> CompletedProcess[str]:
        """Run ``args`` to completion."""
        ...


class Environment(Protocol):
    """Where an agent works: its directories, shell, and network."""

    base_dir: Path | str | None
    """Resource root; None makes working_dir its own absolute root."""

    working_dir: Path | str
    """Directory the agent works in."""

    shell: Shell
    """What runs the agent's commands."""

    network: Client
    """What sends the agent's HTTP requests."""

    async def aclose(self) -> None:
        """Release what the environment holds."""
        ...


class Switchboard(Protocol):
    """Carries messages between a campaign's agents, each known by its key."""

    def list_peers(self, name: str) -> list[str]:
        """Return the keys of the agents that agent ``name`` can message."""
        ...

    def send_message(self, content: str, *, sender: str, recipient: str) -> bool:
        """Send ``content`` to ``recipient``; return whether it was delivered."""
        ...


class Budget(Protocol):
    """What one run of a campaign may use, across all its agents."""

    def charge(self, amount: float, *, unit: str, agent: str) -> None:
        """Record that ``agent`` used ``amount`` of ``unit``, e.g. ``tokens``."""
        ...

    async def exhausted(self) -> None:
        """Return once the campaign must stop."""
        ...


class Goal(Protocol):
    """What a campaign is trying to reach; meeting it ends the campaign early."""

    async def met(self, agents: Mapping[str, Task[None]]) -> None:
        """Return once the goal is met; ``agents`` holds each agent's task by key."""
        ...


class ExperimentConfig(Fig["Experiment"]):
    """What every experiment's config holds; inherit it in a nested ``Config``."""

    study_name: str = ""
    """Grouping prefix shared across a family of experiments."""

    experiment_name: str = ""
    """Experiment name within a study, e.g. ``campaign000``."""

    doc: str = ""
    """Short summary of the research objective, for readers; agents never see it."""

    base_dir: Path | str | None = "/opt/scratch"
    """Resource root; None makes working_dir its own absolute root."""

    working_dir: Path | str = "/runs/{study_name}/{experiment_name}"
    """Directory the experiment works in: a str is a template under base_dir, a Path
    is literal. Nothing fills the template yet; it is passed on as written."""


class Experiment(Protocol):
    """A runnable unit of research."""

    def run(self, *args: str) -> None:
        """Run the experiment; ``args`` are what its launcher did not parse."""
        ...
