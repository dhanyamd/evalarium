"""Run a campaign: agents that share environments, a switchboard, and a budget.

The campaign's config holds each skill, prompt, and environment under a key; an
agent's config lists the keys it gets.

Typical usage example:

  >>> from configgle import Fig, Makes
  >>> from evalarium.experimental.community.campaign import Campaign
  >>> from evalarium.experimental.community.types import AgentConfig
  >>> import asyncio

  >>> class Desk:
  ...     '''An environment; a real one also sets ``shell`` and ``network``.'''
  ...
  ...     class Config(Fig["Desk"]):
  ...         pass
  ...
  ...     def __init__(self, config: Config) -> None:
  ...         del config
  ...
  ...     async def aclose(self) -> None:
  ...         print("desk closed")

  >>> class Greeter:
  ...     '''An agent.'''
  ...
  ...     class Config(Makes["Greeter"], AgentConfig):
  ...         pass
  ...
  ...     def __init__(self, config: Config) -> None:
  ...         del config
  ...
  ...     async def run(self, name: str, *, resources: AgentResources) -> None:
  ...         resources.budget.charge(1, unit="greetings", agent=name)
  ...         print(name, "says", *resources.prompts)

  >>> class OneMinute:
  ...     '''A budget of time, whatever the agents charge.'''
  ...
  ...     class Config(Fig["OneMinute"]):
  ...         pass
  ...
  ...     def __init__(self, config: Config) -> None:
  ...         del config
  ...
  ...     def charge(self, amount: float, *, unit: str, agent: str) -> None:
  ...         del amount, unit, agent
  ...
  ...     async def exhausted(self) -> None:
  ...         await asyncio.sleep(60)

  >>> cfg = Campaign.Config()
  >>> cfg.budget = OneMinute.Config()
  >>> cfg.prompts["greeting"] = "hello"
  >>> cfg.environments["desk"] = Desk.Config()
  >>> for name in ("ada", "bob"):
  ...     agent = cfg.agents[name] = Greeter.Config()
  ...     agent.prompts = ("greeting",)
  ...     agent.environment = "desk"
  >>> cfg.make().run()
  ada says hello
  bob says hello
  desk closed
"""

from __future__ import annotations

from contextlib import AsyncExitStack, aclosing
from dataclasses import field
from pathlib import Path
from typing import TYPE_CHECKING, override

import asyncio

from configgle import Fig, Makeable, Makes

from evalarium.experimental.community.types import (
    AgentConfig,
    AgentResources,
    Budget,
    Environment,
    Experiment,
    ExperimentConfig,
    Goal,
    Switchboard,
)


if TYPE_CHECKING:
    from asyncio import Task
    from collections.abc import Mapping


__all__ = ["Campaign", "DummySwitchboard"]


class DummySwitchboard:
    """A switchboard that connects nobody."""

    class Config(Fig["DummySwitchboard"]):
        pass

    def __init__(self, config: Config) -> None:
        del config

    def list_peers(self, name: str) -> list[str]:
        """Return no agents."""
        del name
        return []

    def send_message(self, content: str, *, sender: str, recipient: str) -> bool:
        """Deliver nothing; return False."""
        del content, sender, recipient
        return False


class Campaign(Experiment):
    """An experiment run by several agents at once.

    - Every agent starts together.
    - Agents whose configs give the same environment key share one environment.
    - The run ends when every agent finishes, a goal is met, or the budget is
      exhausted. Agents still running are then cancelled.
    - An agent that raises cancels the rest, and ``run`` raises an
      ``ExceptionGroup`` holding its error.
    - Environments close last, however the run ends.
    - Each run builds its own agents, environments, and budget.
    """

    class Config(Makes["Campaign"], ExperimentConfig):
        skills: dict[str, Path | str] = field(default_factory=dict[str, Path | str])
        """Skills by the key an agent's config lists."""

        prompts: dict[str, Path | str] = field(default_factory=dict[str, Path | str])
        """Prompts by the key an agent's config lists."""

        environments: dict[str, Makeable[Environment]] = field(
            default_factory=dict[str, Makeable[Environment]],
        )
        """Environments by the key an agent's config gives."""

        switchboard: Makeable[Switchboard] = field(
            default_factory=DummySwitchboard.Config,
        )
        """What carries messages between the agents; by default, nothing does."""

        agents: dict[str, AgentConfig] = field(default_factory=dict[str, AgentConfig])
        """Agents by key, the name each runs as; at least one is required."""

        budget: Makeable[Budget] | None = None
        """What the campaign may use before its agents are cancelled; required."""

        goals: list[Makeable[Goal]] = field(default_factory=list[Makeable[Goal]])
        """What ends the campaign early; the first to be met does."""

    def __init__(self, config: Config) -> None:
        if not config.agents:
            raise ValueError("Campaign has no agents.")
        if config.budget is None:
            raise ValueError("Campaign has no budget.")
        unknown = [
            f"agent {name!r}: unknown {kind} {key!r}"
            for name, agent in config.agents.items()
            for kind, keys, known in (
                ("skill", agent.skills, config.skills),
                ("prompt", agent.prompts, config.prompts),
                ("environment", (agent.environment,), config.environments),
            )
            for key in keys
            if key not in known
        ]
        if unknown:
            raise ValueError("; ".join(unknown))
        self.config = config
        self._budget = config.budget
        self._switchboard = config.switchboard.make()
        self._goals = [goal.make() for goal in config.goals]

    @override
    def run(self, *args: str) -> None:
        """Run the campaign to its end; ``args`` are ignored."""
        del args
        asyncio.run(self._run())

    async def _run(self) -> None:
        """Build the environments, run the agents, then close the environments."""
        async with AsyncExitStack() as stack:
            environments: dict[str, Environment] = {}
            for key, config in self.config.environments.items():
                environment = await stack.enter_async_context(aclosing(config.make()))
                environment.base_dir = self.config.base_dir
                environment.working_dir = self.config.working_dir
                environments[key] = environment
            await self._run_agents(environments)

    async def _run_agents(self, environments: Mapping[str, Environment]) -> None:
        """Run the agents until the campaign ends; one failure cancels the rest."""
        budget = self._budget.make()
        async with asyncio.TaskGroup() as group:
            agents: dict[str, Task[None]] = {}
            for name, config in self.config.agents.items():
                resources = AgentResources(
                    skills={key: self.config.skills[key] for key in config.skills},
                    prompts=tuple(self.config.prompts[key] for key in config.prompts),
                    environment=environments[config.environment],
                    switchboard=self._switchboard,
                    budget=budget,
                )
                agents[name] = group.create_task(
                    config.make().run(name, resources=resources),
                )
            endings = [
                group.create_task(budget.exhausted()),
                *(group.create_task(goal.met(agents)) for goal in self._goals),
            ]
            finished = asyncio.ensure_future(asyncio.wait(agents.values()))
            try:
                await asyncio.wait(
                    [finished, *endings],
                    return_when=asyncio.FIRST_COMPLETED,
                )
            finally:
                finished.cancel()
            for task in (*agents.values(), *endings):
                task.cancel()
