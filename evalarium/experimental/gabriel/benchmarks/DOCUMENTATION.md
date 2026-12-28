# Benchmark documentation standard

Every live benchmark must be understandable without reading the panel
executors and evaluators.
If a topic, category, panel, or case cannot be explained from its README
and `topic.json`, it is not ready for the catalog.

Downloaded datasets, corpora, indexes, gold, holdouts, traces, and run
outputs stay outside Git. The default cache is
`~/.cache/rekursiv-ai/evalarium/`. Set `REKURSIV_DATA_DIR` to keep those
files somewhere else. Evalarium stores only IDs, scorers, and
documentation. A live panel may download the slice it needs into that
cache. A failed download reports `unavailable`.

## Required files

```text
benchmarks/catalog/<repo>/README.md
benchmarks/catalog/<repo>/<topic>/README.md
benchmarks/catalog/<repo>/<topic>/topic.json
benchmarks/catalog/<repo>/<topic>/categories/<category>/README.md
benchmarks/catalog/<repo>/<topic>/categories/<category>/panels/<panel>/README.md
benchmarks/catalog/<repo>/<topic>/categories/<category>/panels/<panel>/cases.json
```

A panel with 20 or fewer cases also needs
`panels/<panel>/cases.md`, with one section per case.

A panel with more than 20 cases documents the case contract in the panel
README and keeps the ID list in `cases.json`. It does not paste payloads
into Git.

## Repo README

Must state:

1. Which Rekursiv system is measured.
2. The live topics and what each topic measures.
3. Whether each topic is a library measurement or an evaluation-started
   Sagent measurement.
4. How an operator supplies local data, without naming one machine's
   directories.
5. What was archived and why.

## Topic README

Must state:

1. The research question.
2. What is measured and what is excluded.
3. Library versus Sagent-session execution.
4. Categories and panels, with case counts and status.
5. Native metrics. Do not average unrelated panels into one score.
6. Local data layout, gold isolation, and whether the panel downloads.
7. Known gaps.

## Category README

Must state:

1. The capability this category groups.
2. Why these panels belong together.
3. The panels, substrates, and case counts.
4. What a successful category result would tell a feature decision.

## Panel README

Must state:

1. The measurement surface and substrate.
2. Who does the work: the owning repo, or Sagent started by an evaluation.
3. Case count, split, and independent unit.
4. Input the system under test receives.
5. Gold location and isolation rule.
6. Native metrics and how a case is valid or invalid.
7. Local asset paths.
8. Cost, memory, and known gaps.
9. Why this panel is meaningful.

## Case documentation

Each documented case must state:

1. Stable case ID.
2. What the case asks or supplies.
3. Which source material is permitted.
4. What the scorer checks.
5. Why the case is in the panel.

Case docs may describe the task. They must not publish gold answers,
expected source IDs, or other evaluator-only labels.

## `topic.json`

`topic.json` is the machine-readable twin of the READMEs. It holds the topic,
its categories, and each category's panels. Topic, category, and panel
`objective` fields must say what is measured. Panel `metadata` must name the
benchmark, status, native metrics, execution path, and local asset roots.
