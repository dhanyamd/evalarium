# Category: retrieval

Topic: `web_knowledge_access`
Category: `retrieval`

## Capability

This category groups library panels that turn a source document into
usable text or ranked evidence. The live catalog currently keeps only
HTML extraction.

## Panels

| Panel | Substrate | Cases | Why it is here |
| --- | --- | ---: | --- |
| [`webmainbench`](panels/webmainbench/README.md) | WebMainBench annotated HTML | 350 | Extraction quality moved when WeSearch changed extractors |

## Feature decision

A change to `html_to_text`, the default extractor, or HTML cleanup should
move this category's `token_f1`. A change that only affects search or
agent tools should leave it unchanged.
