# Evaluations

`core/` contains reusable evaluation mechanics. Concrete evaluation protocols
live under `catalog/`, so the core remains easy to find as the catalog grows.

An `Evaluation.Config` is one complete, reproducible research experiment. It
composes named campaigns and/or catalog benchmarks and contains every setting
needed to execute that experiment. An attached benchmark may name the panels
and cases this evaluation measures. A/B comparison is
represented by multiple complete evaluation configs, just as PriML
represents alternatives as separate experiments (`exp000`, `exp001`).

`EvaluationRunner` sequences those complete configs and repetitions. Reporting
then compares their receipts; the evaluation definition does not contain a
hidden arm-expansion mechanism. Sagent records the scientific history of each
evaluation in Trackinizer, the same way it records PriML experiments.

Concrete evaluations live under [`catalog/`](catalog/) until promoted. Shared
composition and execution contracts live in [`core/`](core/); campaign
mechanics remain in [`../campaigns/core/`](../campaigns/core/) and benchmark
mechanics remain in [`../benchmarks/core/`](../benchmarks/core/).

Launch and comparison instructions for agents are in
[`skills/catalog/evalarium-evaluation/SKILL.md`](../skills/catalog/evalarium-evaluation/SKILL.md).
