---
name: evalarium
description: ALWAYS invoke this skill when using or editing Evalarium -- defining a campaign, benchmark, or evaluation, deciding which Evalarium package code belongs in, or reviewing Evalarium configs. Do not write Evalarium code without invoking first.
---

# evalarium

Evalarium defines, launches, measures, and compares research procedures.
Read the `configgle` skill for Config mechanics (`Fig`, `make()`,
`finalize()`, `pprint`, `udiff`). This skill covers what Evalarium's
configs MEAN and where new code belongs.

When the job is to run or compare evaluations, also invoke
`evalarium-evaluation`. When an agent is recording an Evalarium run in
Trackinizer, also invoke `evalarium-record`.

Skill layers and ownership are in [`README.md`](../../README.md).

## 0. Principles

An evaluation's entire state is one config tree. Every rule below follows
from that.

1. **Campaign** is a reusable autonomous procedure: prompts, skills, and
   declared inputs.
2. **Benchmark** is a reusable measurement procedure: facts, panels, cases,
   and scoring.
3. **Evaluation** is one complete experiment. It composes named campaigns
   and/or benchmarks and contains every setting needed to execute that
   experiment.
4. **A/B** is multiple complete `Evaluation.Config`s, the same way PriML
   represents alternatives as `exp000` and `exp001`.

```python
evaluation.pprint()
baseline.udiff(systemone, mode="fields")
```

Native work stays in the owning repository:

| Owner | Owns |
| --- | --- |
| Evalarium | campaign definitions, evaluations, benchmarks, scoring, comparisons, local receipts |
| Sagent | session agent loop (one possible agent runtime) |
| KnowOp | session launch and host placement |
| Trackinizer | durable research graph |
| PriML | ML workloads, metrics, checkpoints |
| Configgle | typed configuration |

The agent records Evalarium research in Trackinizer the same way it records
PriML work. Invoke `evalarium-record` for what belongs on that graph.
Evalarium keeps a local `RunReceipt` for launch, measurement, and
comparison.

## 1. Where code belongs

```text
evalarium/experimental/gabriel/
  campaigns/core/     reusable campaign mechanics
  campaigns/catalog/  concrete campaigns
  benchmarks/core/    reusable measurement contracts and reporting
  benchmarks/catalog/ concrete benchmark suites
  evals/core/         evaluation composition, launch, receipts, comparison
  evals/catalog/      concrete evaluation protocols
  shared/runtime/     Configgle launch settings and local runtime loading
  shared/prompts/     prompt types, renderer, and shared blocks
  skills/core/        native catalog, download, and session install
  skills/catalog/     Evalarium SKILL.md files
```

- New procedure wording, skills, or inputs → `campaigns/catalog/<name>/`
- New measurement suite → `benchmarks/catalog/`
- New complete experiment or A/B pair → `evals/catalog/<name>/experiments.py`
- Shared launch settings → `shared/runtime/`
- Generic prompt types and shared prompt wording → `shared/prompts/`

Campaign core must not import a concrete campaign. Benchmark core must not
launch campaigns. Evaluation core composes both.

Write it local first. Promote only after a second caller needs the same
piece.

## 2. Campaigns

A campaign names the procedure. It does not launch itself.

```python
def oscillator() -> Campaign.Config:
    campaign = Campaign.Config()
    campaign.name = "oscillator"
    prompt = campaign.prompt = Prompt.Config()
    prompt.blocks["campaign"] = campaign_dir / "prompts" / "campaign.md"
    return campaign
```

- `prompt` is ordered markdown blocks.
- `skills` are optional campaign procedure skills for the swarm.
- `input_manifest` declares the campaign's input contract.

Live campaigns currently ship no campaign `SKILL.md`. Recording uses
`evalarium-record`. Native PriML, Trax, and KnowOp instructions stay in
those repositories' skills.

## 3. Benchmarks

A benchmark measures a candidate or workload. It does not run a research
swarm.

The factual hierarchy is:

```text
Repo → Topic → Category → Panel → Case
```

`Benchmark.Config` binds a topic file and panel bindings. An evaluation
attaches that benchmark and may name the panels and cases it measures.
Datasets and holdouts stay outside Git.

A/B comparisons belong in `evals/`, not in a benchmark package.

## 4. Evaluations

One `Evaluation.Config` is one complete experiment.

```python
def webmainbench() -> Evaluation.Config:
    """Library layer: measure WeSearch HTML extraction on WebMainBench."""
    evaluation = Evaluation.Config()
    evaluation.benchmarks = (web_knowledge_access(),)
    return evaluation
```

A fork calls the named parent and changes one thing:

```python
def wcxb() -> Evaluation.Config:
    """Sagent layer: fetch WCXB pages, then score both WeSearch benchmarks."""
    evaluation = Evaluation.Config()
    evaluation.benchmarks = (web_knowledge_access(), agentic_research())
    evaluation.executor = KnowOpExecutor.Config()
    return evaluation
```

- The factory docstring is the human contract. Launch copies it onto `doc`.
- Launch fills `name` from the catalog package and factory, such as
  `wesearch_example.webmainbench`. An explicit `name` wins.
- `campaigns` are named compositions. `benchmarks` are the catalog benchmarks this evaluation measures.
- `runtime` owns declared launch settings, including the execution budget and `runtime.trackinizer` for the graph, restore, export, and local deployment. Machine paths overlay at launch from that evaluation's local runtime file.
- `executor` launches Sagent work. A campaign evaluation uses KnowOp when this is empty. A Sagent evaluation without a campaign sets KnowOp.
- `collector` turns native artifacts into measured metrics.
- `prompt` is the evaluation prompt. Live Sagent evals declare the native
  skills launch provides so Sagent records the outer evaluation.
- `runtime.knowop.session_environment` holds static session values.
  `session_paths` names run directories created under the output dir.

There is no treatment list in evaluation core. Each arm is a complete
factory.

## 5. Receipts and scientific history

`RunReceipt` is a local control record: status, native ids, artifact
paths, metrics, config hashes, and failure reason.

The agent writes the durable scientific record in Trackinizer. The
`evalarium-record` skill lists the `Issue` root, outer Evalarium Experiment,
benchmark receipt recording, and links to nested native records. PriML and
Trax own the inner native work.

Do not add Evalarium notebook layers that copy native graphs, journals, or
full configs into receipts. Collectors write measured metrics. Comparison
reads `receipt.metrics`.

## 6. Checks

```bash
uv run python -m evalarium.experimental.gabriel.shared.validation
uv run pytest evalarium/experimental/gabriel
```

Launch and comparison commands live in the `evalarium-evaluation` skill.
Trackinizer recording lives in the `evalarium-record` skill.
