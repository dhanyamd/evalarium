# Benchmark catalog

This directory contains concrete benchmark suites. Each suite owns its cases,
panel executors and evaluators, and benchmark-specific reporting.

- `wesearch/` — WeSearch extraction and Sagent WCXB live-page measurement.

Every live topic, category, panel, and small-panel case must follow
[`../DOCUMENTATION.md`](../DOCUMENTATION.md). Downloaded datasets stay
outside Evalarium.

Reusable benchmark mechanics belong in [`../core/`](../core/).
