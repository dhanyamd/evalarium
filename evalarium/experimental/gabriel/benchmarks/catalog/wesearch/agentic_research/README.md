# Topic: agentic research

Repo: `wesearch`
Topic: `agentic_research`

## Research question

Can Sagent recover the main content of a live page by using WeSearch
fetch together with its other tools?

## What this topic measures

This topic measures Sagent using WeSearch. The WeSearch example
evaluation starts Sagent through KnowOp. Sagent receives declared WCXB
URLs, fetches those live pages, and copies the verbatim main content
into one text file per case. This benchmark loads those files and
scores the copied text.

The benchmark scores the Sagent report. It does not start Sagent.

Closed-corpus `doc_id` citation tasks stay archived. Current WeSearch no
longer ships the old evidence index, and a local JSONL can be solved with
`Read` and `Grep`. BrowseComp-Plus stays archived while live web search
is outside the current live catalog.

## At a glance

| Category | Panel | Cases | Split | Status |
| --- | --- | ---: | --- | --- |
| [`fetch`](categories/fetch/README.md) | [`wcxb`](categories/fetch/panels/wcxb/README.md) | 3 | development | active |

## Metrics

Native metrics are `primary_score`, `token_f1`, `char_similarity`, and
`title_match`. The topic reports those metrics. It does not invent a
combined WeSearch score.

## Data

Prepared assets:

- gold: `artifacts/wcxb/dev/ground-truth/`

The default cache is
`~/.cache/rekursiv-ai/evalarium/wesearch/agentic_research/`.
Set `REKURSIV_DATA_DIR` to override that root.

If those files are missing, the panel downloads only
`dev/ground-truth/2869.json`, `0361.json`, and `0537.json` from
`murrough-foley/web-content-extraction-benchmark` at revision
`be72432cfa012ac918af47010bf106a2801afeef`.

Sagent receives solver-visible URLs with no gold text. Gold stays
evaluator-only.

## Comparison

The library WebMainBench panel scores `html_to_text` on frozen HTML.
This panel scores Sagent's live fetch and reading of three WCXB pages.
The two scores answer different questions and are not averaged.

## Gaps

The live panel is a three-page proof split. Live pages can change after
the gold annotation. Search, paper lookup, and browser tasks stay
unmeasured here. The scorer uses token overlap, not a judge model.
