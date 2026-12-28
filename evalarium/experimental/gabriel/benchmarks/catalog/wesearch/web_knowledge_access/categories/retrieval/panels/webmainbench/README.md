# Panel: webmainbench

Topic: `web_knowledge_access`
Category: `retrieval`
Panel: `webmainbench`

## Measurement surface

One case is one WebMainBench page. The case ID is the dataset `track_id`.
The runner reads `clean_html` and `url`, calls current WeSearch
`html_to_text` with the default `html2text` extractor, and scores the
extracted text against annotated main content.

WeSearch does the work. KnowOp and Sagent are not launched.

## Cases

- Count: 350
- Split: development (`inputs.jsonl` split `dev`)
- Independent unit: one HTML page
- ID list: [`cases.json`](cases.json)
- Payloads: downloaded cache files, not Git

The development split is the live panel. Validation and locked pages are
not scored here.

## Inputs and gold

| Role | Location |
| --- | --- |
| HTML inputs | `artifacts/webmainbench/inputs.jsonl` |
| Gold main content | `artifacts/webmainbench/dev_val_gt.jsonl` |

Each input row has `track_id`, `url`, `clean_html`, `split`, and `meta`.
`meta` records whether the page has code, tables, equations, language,
level, and style. Gold rows have `track_id` and `groundtruth_content`.

The extractor sees HTML and URL. The scorer sees extracted text and gold.
Gold stays evaluator-only.

## Metrics

| Metric | Meaning |
| --- | --- |
| `token_f1` | Token overlap F1 between extracted text and gold main content |
| `char_similarity` | Character-bigram Jaccard similarity after whitespace normalization |

A case is valid when the runner produced both metrics. A missing cache
file is downloaded and prepared. A failed download makes the panel
`unavailable`.

## Cost and memory

The prepared inputs file is the 350-page development slice. The first
run downloads the 109 MB source dump, then keeps only that slice. The
runner streams one page at a time. It refuses to start when available
memory is below 1.5 GiB plus the planned read. Historical full-suite
extraction was CPU-only and did not need a GPU.

## Why this panel is meaningful

WebMainBench is an annotated HTML main-content set. Historical WeSearch
work used it to decide extractor changes: a 50-case slice moved from
about `0.44` to `0.58` token F1 when extraction changed. Current WeSearch
still ships `html_to_text`, so this panel measures a live library surface.

## Comparison

The native metric is `token_f1`. Historical WeSearch W5 scored the full
545-page suite at `token_f1_mean` `0.5880`. This live panel scores the
350-page development split. Prepared gold covers those 350 development
pages (`dev_val_gt.jsonl`). The locked pages are not downloaded, so this
panel cannot reproduce the 545-page W5 number. Compare a live run to
other 350-page development scores on the same metric.

## Gaps

This panel does not score code, table, or equation F1 separately, even
though `meta` marks those pages. It does not measure live fetch quality.
Validation pages stay unscored in the live catalog.
