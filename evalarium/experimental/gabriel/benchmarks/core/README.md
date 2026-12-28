# Benchmark core

`benchmarks.core` is the domain-neutral measurement library shared by every
benchmark family. Catalog packages bind panel executors and evaluators.
Evaluation launch runs a bound benchmark through `BenchmarkRunExecutor`.

It must not import campaign runtimes or a concrete benchmark family.
Large datasets, indexes, traces, and run outputs remain outside Git. Core
declares and verifies them; it never downloads data implicitly.

## Layout

| Path | Responsibility |
| --- | --- |
| [`definition/benchmark.py`](definition/benchmark.py) | Configgle recipe: topic file and panel bindings |
| [`manifest/facts.py`](manifest/facts.py) | Resolved facts: topic, category, panel, case, suite, provenance |
| [`manifest/loaders.py`](manifest/loaders.py) | Load `topic.json` and `cases.json` into those facts |
| [`manifest/manifests.py`](manifest/manifests.py) | Case-manifest provenance checks |
| [`execution/contracts.py`](execution/contracts.py) | Panel executor, evaluator, and case-provider protocols, plus case results |
| [`execution/providers.py`](execution/providers.py) | `ManifestCaseProvider` |
| [`execution/prepare.py`](execution/prepare.py) | Load a made recipe and apply the evaluation's panel and case slice |
| [`execution/runner.py`](execution/runner.py) | Run the selected panels and collect case results |
| [`execution/report.py`](execution/report.py) | Aggregate case results into `BenchmarkReport` |

## Hierarchy

```text
Repo
└── Topic
    └── Category
        └── Panel
            └── Case
```

The factual hierarchy lives in `topic.json` under categories and is loaded
into `ResolvedBenchmark`. Categories own the panels.
`ResolvedBenchmark.panels` is that category panel list. `Benchmark.Config`
names that topic file and injects panel bindings. An evaluation may then
name the panels and cases it measures.
The repository owner is the `repo` field on the factual benchmark.

`PanelDefinition.cases` holds executable cases when they are already
materialized. A panel may instead declare `case_manifests`; then a
`BenchmarkCaseProvider` materializes cases at run time.

A panel executor implements `execute_panel`. A panel evaluator implements
`evaluate_panel`. The runner passes the selected cases together and collects
one result per case.

## How a run flows

```text
Benchmark.Config
  → load_benchmark_from_config()
  → panels_for_benchmark_run()
  → run_benchmark()
  → panel executor and evaluator
  → BenchmarkReport
```

Evaluation launch owns receipts and comparison. Catalog documentation rules
live in [`../DOCUMENTATION.md`](../DOCUMENTATION.md).
