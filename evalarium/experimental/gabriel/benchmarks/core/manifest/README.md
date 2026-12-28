# Benchmark manifests and resolved facts

This directory contains the plain benchmark facts loaded from manifests.

`facts.py` contains the resolved `ResolvedBenchmark` hierarchy and related
case and provenance records. Categories own the panels.
`ResolvedBenchmark.panels` is derived from those categories. `loaders.py`
reads category-nested `topic.json` and `cases.json` into those facts with
Treekle. `manifests.py` checks case-manifest provenance. These records are
not Configgle definitions; Configgle composition is in `../definition/`.
