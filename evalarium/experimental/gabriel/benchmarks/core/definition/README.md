# Benchmark Configgle definitions

This directory contains only the Configgle definitions used to bind and
vary benchmarks:

- `Benchmark.Config` — one topic file, the panel bindings that measure it, and
  the optional panel and case slice for one evaluation;
- `Panel.Config` — the injected executor, evaluator, and case provider.

These objects are not loaded benchmark facts. Facts and manifest loaders live
in `../manifest/`. Loading a recipe lives in `../execution/prepare.py`.
An evaluation attaches its own copy of a catalog benchmark and may set that
slice.
