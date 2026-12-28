---
name: evalarium-record
description: ALWAYS invoke this skill when an agent runs an Evalarium campaign or evaluation, reads a RunReceipt to record results, or decides what Evalarium work to write into Trackinizer. Do not leave the Evalarium scientific record only in a local receipt or in Chat -- invoke first.
---

# evalarium-record

This skill defines what an agent records in Trackinizer for an Evalarium
campaign, benchmark, or evaluation.

Evalarium Python code runs workloads and writes local `RunReceipt` JSON files;
it does not auto-write scientific records to Trackinizer. Just like PriML,
**the agent** does the semantic reasoning and writes the durable scientific
graph using the `trax-*` skills.

Inner native work stays in the owning skills:

- Issue root & decomposition: `trax-issue`
- PriML attempts: `priml`
- Experiment fields & lifecycle: `trax` and `trax-experiment`
- Source revisions: `trax-codechange`
- Literature & web evidence: `trax-websearch`, `trax-webresult`, `trax-paper`
- Hypotheses & claims: `trax-belief`
- Campaign procedure: the campaign prompt

## 1. Two roles: outer agent vs. campaign agent

- **Outer agent** (the agent running `evalarium-evaluation`): owns the
  overarching `Issue` (research question), launches every evaluation in the
  protocol (benchmarks and campaigns alike), reads each `RunReceipt`, records
  every result in Trackinizer, and synthesizes cross-layer `Belief` nodes.
- **Campaign agent / swarm** (the agent running inside a launched campaign
  session): owns its nested native trials (e.g., PriML experiments),
  `CodeChange` rows, `WebSearch` / `WebResult` / `Paper` sources, and
  campaign-local `Belief` nodes, linked back to the outer `Experiment` when
  one exists.

## 2. `Issue` root first

Start the study with a Trackinizer `Issue` stating the research question (and
use `narrows` / `requires` when splitting into sub-questions). Link every
evaluation `Experiment` back to that `Issue` via `produced_by`.

## 3. Recording every `RunReceipt` (benchmarks and campaigns)

After each evaluation finishes — **including library-only benchmarks and
agentic evals that do not touch Trackinizer themselves** — read its
`RunReceipt` and record one `Experiment` in Trackinizer with:

- `title` and objective matching the evaluation factory docstring
- `config`: resolved configuration identity (`provenance.resolved_config_sha256`),
  composed campaigns/benchmarks, and key overrides
- `codechanges`: linked `CodeChange` row(s) using the full 40-char SHA from
  `native_revisions` (or `git rev-parse HEAD`)
- `outcome`: exact measured metrics from `receipt.metrics`, including split /
  denominator / condition (never a bare number)
- artifact paths (receipt path, benchmark report paths, native result JSON,
  KnowOp session ID when present)
- terminal `status`: `complete`, or `invalid` / `abandoned` with the reason

Negative and failed runs stay on the graph. Do not invent metrics.

## 4. Outer `Experiment` and nested campaign work

When running a live campaign with Trackinizer enabled:

1. Create one outer `Experiment` (status `active`) linked to the study `Issue`
   at the start of the run.
2. Link nested native work (`Experiment` trials, `CodeChange`, `WebSearch`,
   `WebResult`, `Paper`, `Belief`) to the outer `Experiment`.
3. Update the outer `Experiment` in place to `complete` (or `invalid` /
   `abandoned`) with outcome, declared metrics, and artifact paths before the
   run ends.

## 5. `trax-*` lifecycle checklist

- **Update in place:** transition the **same** `Experiment` row from `active`
  to `complete` (with `outcome`). Never create a second `Experiment` row to
  record the result of the same trial.
- **Real `CodeChange` rows:** link full 40-char SHAs via `Experiment.codechanges`
  rather than pasting SHAs only in prose or `config`.
- **Promote papers:** record academic/arXiv sources as `Paper` nodes (with
  bibliographic fields), not only as `WebResult` rows.
- **Synthesize `Belief` nodes:** state what the evidence supports or refutes
  with `judgement`, `confidence`, and `proves` / `favors` edges from the
  completed `Experiment` and `Paper` nodes.

## 6. What stays in Evalarium

The local `RunReceipt` remains Evalarium's control record for launch,
measurement, and comparison: status, native IDs, artifact paths, metrics, and
config hashes.

Do not copy the Trackinizer graph, session journal, or full config into that
receipt. Collectors write measured metrics. Comparison reads `receipt.metrics`.

## 7. How to write

When running inside KnowOp, use KnowOp's authenticated Trackinizer tool
surface (`KnowOp trax.read` / `KnowOp trax.write`) or the preflighted
`TRAX_EXECUTABLE`. Use the Trax skills for grammar and field completeness.
