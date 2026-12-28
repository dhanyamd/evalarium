# WeSearch WCXB task

Fetch the declared live pages yourself. Use any of Sagent's tools.
WeSearch is how you fetch a page. These cases give a URL. They do not
need web search. Do this work yourself. Do not spawn workers. Fetch each
declared URL. Follow pagination only when `WebFetch` omitted lines from
that declared page.

The session environment provides:

- `WESEARCH_QUESTIONS_PATH` — solver-visible questions file with case IDs,
  URLs, and no gold text
- `WESEARCH_RESULT_DIR` — directory for one result text file and one
  metadata JSON file per case

Read only that questions file. Take each `case_id` from that file. Do not
read WCXB gold, local HTML dumps, or any other evaluator-only asset. Do
not invent page text. If a live page does not load, abstain on that case.

If `WebFetch` says lines were omitted, recover the full page text with
another Sagent tool before copying. Do not invent the omitted lines.
Do not append a note that content was omitted.

For each page, copy the fetched main content as page text. Do not
summarize, paraphrase, shorten, or rewrite it. Keep the page body:
headings, paragraphs, lists, and code. Drop only site chrome such as
menus, cookie banners, and unrelated navigation.

Write the verbatim main content to `WESEARCH_RESULT_DIR/<case_id>.txt`
as plain text. Keep quotes, backslashes, and newlines as they appear on
the page. Do not wrap that file in JSON.

Write metadata to `WESEARCH_RESULT_DIR/<case_id>.json`. Each metadata
file must contain:

```json
{
  "case_id": "<case_id>",
  "status": "answered",
  "url": "<source url>",
  "title": "<page title>",
  "evidence": [
    {"url": "<source url>", "quote": "<verbatim excerpt>"}
  ]
}
```

Use `"status": "abstained"` when the live page does not support an answer.
Do not put a placeholder in the text file. Write the page text itself.
Each metadata file must be valid JSON. Escape quotes and backslashes in
JSON string values.

Do not stop while any declared `<case_id>.txt` or `<case_id>.json` is
missing. When every case file is written, write the index JSON to the
authoritative result path from the system prompt:

```json
{
  "status": "complete",
  "episodes": [
    {"case_id": "<case_id>", "path": "<WESEARCH_RESULT_DIR>/<case_id>.txt"}
  ]
}
```

Write `"status": "complete"` once every declared text and metadata file
exists. The evaluation scores the page text later. Write
`"status": "incomplete"` only when a declared case file is missing or a
text file is empty.
