# Panel: wcxb

Topic: `agentic_research`
Category: `fetch`
Panel: `wcxb`

## Measurement surface

One case is one WCXB page. Sagent receives the live URL. It fetches the
page with WeSearch and copies the verbatim main content into
`wcxb-pages/<case_id>.txt`. Case metadata stays in
`wcxb-pages/<case_id>.json`. The benchmark scores that copied text
against gold main content.

The evaluation starts Sagent through KnowOp. This panel only scores the
result report. The evaluation runtime still writes the Sagent index to
`campaign-result.json`.

## Cases

- Count: 3
- Split: development
- Independent unit: one page
- ID list: [`cases.json`](cases.json)
- Case notes: [`cases.md`](cases.md)

| Case | Split | Page type | What it asks |
| --- | --- | --- | --- |
| `2869` | development | documentation | Recover the main content of a Git documentation page |
| `0361` | development | article | Recover the main content of an event-management article |
| `0537` | development | forum | Recover the main content of a FreeBSD forum thread |

These three pages are a proof split: one documentation page, one
article, and one forum thread. They are drawn from the public WCXB
development split.

## Inputs and gold

| Role | Location |
| --- | --- |
| Solver-visible URLs | `evals/catalog/wesearch_example/inputs/questions.json` |
| Gold main content | `artifacts/wcxb/dev/ground-truth/` |

Sagent must not read the gold files or the local HTML dumps. The scorer
reads gold after the Sagent session finishes.

## Metrics

| Metric | Meaning |
| --- | --- |
| `token_f1` | Token overlap F1 between reported main content and gold |
| `char_similarity` | Character-bigram Jaccard similarity after whitespace normalization |
| `title_match` | `1.0` when the gold title appears in the reported title or content |
| `primary_score` | `token_f1` |

A missing Sagent report makes the panel `unavailable`. A malformed
metadata file makes that case invalid and the panel incomplete. The other
cases still score. A placeholder, or a missing text or metadata file,
makes the case invalid and the panel incomplete. Completeness is decided
from the case files. Missing gold files are downloaded. A failed
download makes the panel `unavailable`.

## Cost and memory

The three live fetches are small. The Sagent session dominates wall time
and model spend. The scorer refuses to start without 1.5 GiB available
memory.

## Why this panel is meaningful

WCXB is a public web-content extraction set with gold main content.
These cases need a live fetch. A local WeSearch checkout does not contain
the page text. That is the production path Sagent already uses when a
URL is known.

## Gaps

Three pages are a proof split, not the 200-page development set. Live
pages can change after the gold annotation. Case `0232` left this proof
split after the live article diverged from gold. Sagent `WebFetch`
caps a tool result at 50,000 characters, so a long page may need a
second fetch. The scorer does not use a judge model. The WCXB task
prompt is a frozen experimental variable owned by the WeSearch example
evaluation. That prompt asks Sagent to fetch each declared URL, write
the page text as plain text, and write valid metadata JSON.
