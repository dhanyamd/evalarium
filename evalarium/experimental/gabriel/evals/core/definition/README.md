# Evaluation definitions

This directory contains the Configgle definitions for a complete evaluation.

- `evaluation.py` defines `Evaluation` and `Evaluation.Config`.
  `Evaluation.Config.benchmarks` holds the catalog benchmarks this evaluation
  measures. Empty panel and case lists on a benchmark measure the whole
  benchmark.

`Evaluation.Config` injects an `Executor` and a `Collector`. A campaign
evaluation uses KnowOp when `executor` is empty. Those protocols, along
with `PreparedRun` and `ExecutionResult`, live in
[`../execution/contracts.py`](../execution/contracts.py).

A/B alternatives are separate evaluation definitions, not treatment arms
nested inside one definition. Each evaluation runtime may own one
Trackinizer graph and the Trackinizer restore, export, and deployment
settings for that graph. Native campaign and benchmark execution remains
injected from outside this package. Running a made evaluation lives in
[`../execution/`](../execution/).
