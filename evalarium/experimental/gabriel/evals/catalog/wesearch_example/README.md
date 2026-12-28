# WeSearch example

This evaluation is the shareable WeSearch example. It measures the two
live WeSearch panels, then runs the Oscillator campaign with WeSearch
available while Sagent hillclimbs PriML.

| Factory | Launch | What it measures |
| --- | --- | --- |
| `webmainbench` | WeSearch `html_to_text` directly | `web_knowledge_access` / `retrieval/webmainbench` |
| `wcxb` | KnowOp starts Sagent on the WCXB task, then both benchmarks score | WebMainBench extraction and Sagent live-page reports |
| `oscillator` | KnowOp starts Sagent on the existing Oscillator campaign | Oscillator improvement under the campaign budget |

## Launch

Inspect a factory, then run it with the local runtime manifest:

```bash
uv run python -m evalarium.experimental.gabriel.evals.core.execution \
    evalarium.experimental.gabriel.evals.catalog.wesearch_example.experiments.webmainbench \
    --local-runtime runtime.local.json \
    --output-dir runs/webmainbench

uv run python -m evalarium.experimental.gabriel.evals.core.execution \
    evalarium.experimental.gabriel.evals.catalog.wesearch_example.experiments.wcxb \
    --local-runtime runtime.local.json \
    --output-dir runs/wcxb

uv run python -m evalarium.experimental.gabriel.evals.core.execution \
    evalarium.experimental.gabriel.evals.catalog.wesearch_example.experiments.oscillator \
    --local-runtime runtime.local.json \
    --output-dir runs/oscillator
```

`wcxb` and `oscillator` need a connected KnowOp host. The operator supplies
the KnowOp profile in `runtime.local.json`. `oscillator` also needs the
operator Trackinizer graph from the local runtime manifest.

## What the evaluation owns

`wcxb` owns the task prompt and solver-visible URLs. The agentic
benchmark scores the Sagent result.

`oscillator` attaches the existing
[Oscillator campaign](../../../campaigns/catalog/oscillator/README.md).
Launch renders that campaign's prompt, then this evaluation's
[`prompts/oscillator.md`](prompts/oscillator.md): while hillclimbing
Oscillator, use WeSearch to research the option about to be tried. The
WeSearch instruction lives on this evaluation's prompt. Launch fills the
campaign prompt's Trax and PriML placeholders from this evaluation's
runtime. This evaluation leaves KnowOp network scope unset so WeSearch can fetch.

The task prompt is an experimental variable. The receipt records its
SHA-256 and source paths. An A/B that changes WeSearch or Sagent must
keep this prompt fixed. The current WCXB prompt is
[`prompts/wcxb.md`](prompts/wcxb.md). That benchmark session does not use
the research-swarm campaign prompt. The Oscillator evaluation renders the
Oscillator campaign block first, then the shared research-swarm blocks and
the WeSearch evaluation block. Launch downloads the declared native skills
and provides them, with the Evalarium library skills, to Sagent.

Sagent writes the verbatim page text to `wcxb-pages/<case_id>.txt` and
the case metadata to `wcxb-pages/<case_id>.json`. The session also writes
an index to `campaign-result.json`. Each metadata file must be valid JSON.
A placeholder, a malformed metadata file, or a missing text or metadata
file makes the agentic panel incomplete. Completeness is decided from
those case files.

## Cases

The WCXB cases are `2869`, `0361`, and `0537`. Their meanings are
documented in the
[proof panel](../../../benchmarks/catalog/wesearch/agentic_research/categories/fetch/panels/wcxb/README.md).

| Case | Page type |
| --- | --- |
| `2869` | Git documentation |
| `0361` | Event-management article |
| `0537` | FreeBSD forum thread |

## Data

Datasets stay outside Git. The default cache is
`~/.cache/rekursiv-ai/evalarium/wesearch/`. Set `REKURSIV_DATA_DIR` to
keep the same layout under another root. A missing WebMainBench or WCXB
slice is downloaded and prepared before scoring. Gold stays
evaluator-only. A failed download reports `unavailable`.
