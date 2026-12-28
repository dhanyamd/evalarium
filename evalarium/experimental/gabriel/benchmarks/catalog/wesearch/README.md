# WeSearch benchmarks

Repo: `wesearch`.

These suites measure current WeSearch and Sagent using WeSearch. They follow
the documentation standard in
[`../../DOCUMENTATION.md`](../../DOCUMENTATION.md).
The shareable launch path is the
[WeSearch example evaluation](../../../evals/catalog/wesearch_example/README.md).

## Live topics

| Topic | Measures | Execution | Panels / cases |
| --- | --- | --- | ---: |
| [`web_knowledge_access/`](web_knowledge_access/README.md) | HTML main-content extraction | WeSearch library, called directly | 1 / 350 |
| [`agentic_research/`](agentic_research/README.md) | Sagent WCXB live-page reports with WeSearch fetch | Evaluation starts Sagent; benchmark scores the report | 1 / 3 |

## Data

Downloaded WeSearch eval assets stay outside Git. The default cache is:

```text
~/.cache/rekursiv-ai/evalarium/wesearch/<component>/
```

Set `REKURSIV_DATA_DIR` to keep the same layout under another root.
The live panels read:

- `web_knowledge_access/artifacts/webmainbench/inputs.jsonl`
- `web_knowledge_access/artifacts/webmainbench/dev_val_gt.jsonl`
- `agentic_research/artifacts/wcxb/dev/ground-truth/`

A missing slice is downloaded from the pinned public source, prepared,
and reused. Evalarium stores case IDs, scorers, and documentation only.
A failed download reports `unavailable`.
