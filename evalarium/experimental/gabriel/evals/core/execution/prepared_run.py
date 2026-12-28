"""Build the PreparedRun handoff from Evaluation to executors."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

import hashlib
import os

from evalarium.experimental.gabriel.campaigns.core.execution.adapters.trackinizer.environment import (
    build_trackinizer_adapter,
)
from evalarium.experimental.gabriel.campaigns.core.execution.inputs import (
    list_campaign_input_recipe_files,
)
from evalarium.experimental.gabriel.evals.core.execution.contracts import PreparedRun
from evalarium.experimental.gabriel.shared.lib.files import sha256
from evalarium.experimental.gabriel.shared.prompts import render_prompts


if TYPE_CHECKING:
    from collections.abc import Mapping

    from evalarium.experimental.gabriel.benchmarks.core.definition.benchmark import (
        Benchmark,
    )
    from evalarium.experimental.gabriel.campaigns.core.definition.campaign import (
        Campaign,
    )
    from evalarium.experimental.gabriel.evals.core.definition.evaluation import (
        Evaluation,
    )
    from evalarium.experimental.gabriel.shared.prompts import Prompt
    from evalarium.experimental.gabriel.shared.runtime import (
        EvaluationRuntime,
        KnowOpSession,
        SagentModel,
        TrackinizerGraph,
    )
    from evalarium.experimental.gabriel.shared.runtime.definition.execution_budget import (
        ExecutionBudget,
    )


def render_evaluation_prompt(
    prompt: Prompt | None,
    campaigns: Mapping[str, Campaign] | None = None,
) -> tuple[str, tuple[str, ...], str | None]:
    """Compose the ordered prompt sources and hash them.

    Campaign prompt blocks render first, then the evaluation prompt. A missing
    file is skipped.

    Args:
      prompt: The evaluation prompt, if one is declared.
      campaigns: Made campaigns whose prompt blocks precede the evaluation.

    Returns:
      rendered: The composed prompt.
      sources: The files it came from.
      digest: Its SHA-256 digest, or ``None`` when empty.

    """
    rendered, sources = render_prompts(
        *(campaign.prompt for campaign in (campaigns or {}).values()),
        prompt,
    )
    if not rendered:
        return "", (), None
    return (
        rendered,
        tuple(str(path) for path in sources),
        hashlib.sha256(rendered.encode()).hexdigest(),
    )


def declared_skill_paths(campaigns: Mapping[str, Campaign]) -> tuple[Path, ...]:
    """Return campaign skill files, deduplicated.

    Args:
      campaigns: Made campaigns whose skills are declared.

    Returns:
      paths: The skill files, in declaration order.

    """
    paths: list[Path] = []
    for campaign in campaigns.values():
        paths.extend(campaign.skills)
    return tuple(dict.fromkeys(paths))


def skill_digests(campaigns: Mapping[str, Campaign]) -> dict[str, str]:
    """Hash the declared skills that exist, without loading them into the prompt.

    Args:
      campaigns: Made campaigns whose skills are declared.

    Returns:
      digests: Each skill's SHA-256 digest, by path.

    """
    return {
        str(path): sha256(path)
        for path in declared_skill_paths(campaigns)
        if path.is_file()
    }


def input_digests(
    inputs: tuple[Path, ...],
    campaigns: Mapping[str, Campaign],
) -> dict[str, str]:
    """Hash readable campaign and evaluation provenance files.

    Args:
      inputs: Eval-owned provenance files.
      campaigns: Made campaigns whose input manifests may declare more files.

    Returns:
      digests: Each readable input's SHA-256 digest, by file name.

    Missing or unreadable paths are omitted to preserve the existing
    prompt-contract behavior. Required-resource enforcement belongs to the
    native runtime that owns that resource, not to this path collector.

    """
    paths = list(inputs)
    for campaign in campaigns.values():
        paths.extend(list_campaign_input_recipe_files(campaign.input_manifest))
    digests: dict[str, str] = {}
    for path in dict.fromkeys(paths):
        if not path.is_file():
            continue
        try:
            digests[path.name] = sha256(path)
        except OSError:
            continue
    return digests


def build_prepared_run(
    *,
    name: str,
    campaigns: Mapping[str, Campaign],
    prompt: Prompt | None,
    inputs: tuple[Path, ...],
    runtime: EvaluationRuntime,
    budget: ExecutionBudget,
    target: TrackinizerGraph | None,
    evaluation_output_dir: Path | None,
    run_id: str,
    native_revisions: Mapping[str, str] | None = None,
    output_dir: Path | None = None,
    base_config_sha256: str | None = None,
    resolved_config_sha256: str | None = None,
    knowop: KnowOpSession | None = None,
    sagent: SagentModel | None = None,
    skills: tuple[str, ...] = (),
    benchmarks: tuple[Benchmark, ...] = (),
    session_paths: Mapping[str, str] | None = None,
) -> PreparedRun:
    """Build the prepared run shared by the Trackinizer lifecycle and the executor.

    Args:
      name: The evaluation name.
      campaigns: Made campaigns for this run.
      prompt: The evaluation prompt, if one is declared.
      inputs: Eval-owned provenance files.
      runtime: Made launch settings.
      budget: Made session budget.
      target: The Trackinizer graph, if one is selected.
      evaluation_output_dir: Output directory stored on the evaluation.
      run_id: The run.
      native_revisions: The resolved local checkouts' revisions.
      output_dir: Directory for this run's outputs.
      base_config_sha256: Digest of the config before local path overlays.
      resolved_config_sha256: Digest of the resolved config.
      knowop: KnowOp session settings. Defaults to ``runtime.knowop``.
      sagent: Sagent model settings. Defaults to ``runtime.sagent``.
      skills: Native skill names provided to the session.
      benchmarks: Made catalog benchmarks the run may measure.
      session_paths: Session environment names mapped to directories under the
        run output.

    Returns:
      prepared_run: The rendered prompt, digests, environments, and limits.

    """
    rendered_prompt, prompt_sources, prompt_sha256 = render_evaluation_prompt(
        prompt,
        campaigns,
    )
    try:
        launcher_env = runtime.local_launcher_environment()
    except ValueError:
        launcher_env = dict(runtime.launcher_environment)
    pythonpath = checkout_pythonpath(runtime.repositories)
    if pythonpath:
        existing = launcher_env.get("PYTHONPATH", "")
        launcher_env["PYTHONPATH"] = (
            pythonpath + os.pathsep + existing if existing else pythonpath
        )
    prepared_run = PreparedRun(
        campaigns=campaigns,
        run_id=run_id,
        output_dir=(output_dir or evaluation_output_dir or Path(".runs"))
        / name
        / name
        / run_id,
        rendered_prompt=rendered_prompt,
        prompt_sources=prompt_sources,
        prompt_sha256=prompt_sha256,
        skill_sources=tuple(str(path) for path in declared_skill_paths(campaigns)),
        skill_digests=skill_digests(campaigns),
        launcher_env=launcher_env,
        session_env=dict(runtime.knowop.session_environment),
        timeout_seconds=budget.session_limit(),
        native_revisions=dict(native_revisions or {}),
        native_repositories=dict(runtime.repositories),
        selected_target=target,
        input_digests=input_digests(inputs, campaigns),
        base_config_sha256=base_config_sha256,
        resolved_config_sha256=resolved_config_sha256,
        knowop=knowop or runtime.knowop,
        budget=budget,
        sagent=sagent or runtime.sagent,
        skills=skills,
        benchmarks=tuple(benchmarks),
    )
    session_env = dict(prepared_run.session_env)
    session_env.update(_session_path_env(prepared_run.output_dir, session_paths or {}))
    session_env.update(runtime_session_env(prepared_run))
    return replace(prepared_run, session_env=session_env)


def runtime_session_env(prepared_run: PreparedRun) -> dict[str, str]:
    """Return generic session values resolved from the evaluation runtime.

    Args:
      prepared_run: Prepared run whose target is already filled.

    Returns:
      environment: Trax session values.

    """
    env: dict[str, str] = {}
    if prepared_run.selected_target is not None:
        env["TRAX_EXECUTABLE"] = prepared_run.selected_target.trax_invocation()
    priml = prepared_run.native_repositories.get("priml")
    if priml is not None:
        env["PRIML_REPO"] = str(priml)
    wesearch = prepared_run.native_repositories.get("wesearch")
    if wesearch is not None:
        env["WESEARCH_REPO"] = str(wesearch)
    return env


def checkout_pythonpath(repositories: Mapping[str, Path]) -> str:
    """Return the import path for the named Sagent and WeSearch checkouts.

    Args:
      repositories: Local checkouts recorded on the evaluation runtime.

    Returns:
      pythonpath: Repository roots, then those checkouts' virtualenv packages.

    """
    roots: list[str] = []
    packages: list[str] = []
    for owner in ("sagent", "wesearch"):
        repository = repositories.get(owner)
        if repository is None:
            continue
        resolved = repository.expanduser().resolve()
        roots.append(str(resolved))
        packages.extend(_venv_site_packages(resolved))
    return os.pathsep.join([*roots, *packages])


def bind_trackinizer_adapter(evaluation: Evaluation) -> object | None:
    """Build the Trackinizer adapter for a Sagent evaluation.

    Args:
      evaluation: The made evaluation whose adapter is bound.

    Returns:
      adapter: The bound adapter, or ``None`` when this run starts no Sagent
        session or names no Trackinizer graph.

    """
    if not evaluation.launches_sagent:
        evaluation.trackinizer_adapter = None
        return None
    factory = evaluation.runtime.trackinizer.adapter_factory
    if factory is not None:
        evaluation.trackinizer_adapter = factory.make()
        return evaluation.trackinizer_adapter
    if evaluation.target is None:
        evaluation.trackinizer_adapter = None
        return None
    evaluation.trackinizer_adapter = build_trackinizer_adapter(
        evaluation.runtime.trackinizer,
        evaluation.target,
    )
    return evaluation.trackinizer_adapter


def prepare_run(
    evaluation: Evaluation,
    *,
    run_id: str,
    native_revisions: Mapping[str, str] | None = None,
    output_dir: Path | None = None,
) -> PreparedRun:
    """Build the prepared run shared by the Trackinizer lifecycle and the executor.

    Args:
      evaluation: The made evaluation to prepare.
      run_id: The run.
      native_revisions: The resolved local checkouts' revisions.
      output_dir: Directory for this run's outputs.

    Returns:
      prepared_run: The rendered prompt, digests, environments, and limits.

    """
    bind_trackinizer_adapter(evaluation)
    return build_prepared_run(
        name=evaluation.name,
        campaigns=evaluation.campaigns,
        prompt=evaluation.prompt,
        inputs=evaluation.config.inputs,
        runtime=evaluation.runtime,
        budget=evaluation.budget,
        target=evaluation.target,
        evaluation_output_dir=evaluation.output_dir,
        run_id=run_id,
        native_revisions=native_revisions,
        output_dir=output_dir,
        base_config_sha256=evaluation.base_config_sha256,
        resolved_config_sha256=evaluation.resolved_config_sha256,
        knowop=evaluation.runtime.knowop,
        sagent=evaluation.sagent,
        skills=evaluation.skills,
        benchmarks=evaluation.benchmarks,
        session_paths=evaluation.session_paths,
    )


__all__ = [
    "bind_trackinizer_adapter",
    "build_prepared_run",
    "checkout_pythonpath",
    "declared_skill_paths",
    "input_digests",
    "prepare_run",
    "render_evaluation_prompt",
    "runtime_session_env",
    "skill_digests",
]


def _session_path_env(
    output_dir: Path,
    session_paths: Mapping[str, str],
) -> dict[str, str]:
    """Create declared run directories and return their session values."""
    environment: dict[str, str] = {}
    for name, relative in session_paths.items():
        path = (output_dir / relative).resolve()
        path.mkdir(parents=True, exist_ok=True)
        environment[name] = str(path)
    return environment


def _venv_site_packages(repository: Path) -> list[str]:
    """Return ``repository``'s virtualenv package folders, if it has them."""
    lib = repository / ".venv" / "lib"
    if not lib.is_dir():
        return []
    return [str(site) for site in sorted(lib.glob("python*/site-packages"))]
