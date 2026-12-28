# Topic: web knowledge access

Repo: `wesearch`
Topic: `web_knowledge_access`

## Research question

Does current WeSearch extract the main content of a real HTML page well
enough to keep the annotated page text?

## What this topic measures

This topic measures the WeSearch library function
`wesearch.fetch.html_to_text.html_to_text`. The benchmark calls that
function directly. It does not launch KnowOp or Sagent.

It excludes search ranking, live fetch, paper lookup, and agent behavior.
Live fetch is measured by `agentic_research`. Search ranking stays
archived because the live catalog does not currently measure search
ranking.

## At a glance

| Category | Panel | Cases | Split | Status |
| --- | --- | ---: | --- | --- |
| [`retrieval`](categories/retrieval/README.md) | [`webmainbench`](categories/retrieval/panels/webmainbench/README.md) | 350 | development | active |

## Metrics

Native metrics are `token_f1` and `char_similarity`. The topic reports
those metrics. It does not invent a combined WeSearch score.

## Data

Prepared assets:

- inputs: `artifacts/webmainbench/inputs.jsonl`
- gold: `artifacts/webmainbench/dev_val_gt.jsonl`

The default cache is
`~/.cache/rekursiv-ai/evalarium/wesearch/web_knowledge_access/`.
Set `REKURSIV_DATA_DIR` to override that root.

If those files are missing, the panel downloads
`opendatalab/WebMainBench` `WebMainBench_545.jsonl` at revision
`5da0972e9b58d0c7891ae75053ced97c268f52e3`, keeps the 350 development
cases, strips `cc-select` markers, and writes the prepared slice.

Gold stays evaluator-only. The library runner reads HTML and writes
extracted text. The scorer reads gold.

## Comparison

Historical WeSearch W5 scored the full 545-page WebMainBench suite at
`token_f1_mean` `0.5880`. This live topic scores the 350-page development
split with the same `token_f1` metric. Locked gold is not in the local
copy, so a live score is compared to other 350-page development runs.

## Gaps

Validation and locked WebMainBench splits are not in this live panel.
This topic does not measure live fetch quality.
