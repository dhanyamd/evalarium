# Shared support

This directory holds pieces reused by more than one campaign or evaluation.

## Lib

`lib/` contains the small file and JSON helpers reused by campaigns,
benchmarks, and evaluations: `sha256`, `write_json`, `PlainRecord`, and
`plain_dict`.

## Prompts

`prompts/definition/` contains the generic `Prompt` and `PromptBlock` types.
`prompts/` also contains the renderer and markdown blocks reused across
campaigns and evaluations. Campaign and evaluation catalogs still own their
own wording. A prompt block is usually a named markdown path.
`PromptBlock` is used when a block needs a non-default separator.

## Runtime

`runtime/definition/` contains the Configgle launch settings an evaluation
declares: KnowOp, Sagent, budgets, Trackinizer targets,
Trackinizer restore, export, and local deployment, and the evaluation runtime that
nests them. `runtime/local.py` loads machine-specific paths from a gitignored
local manifest.

## Validation

`validation/` is the repository CLI that builds every Configgle factory and
loads benchmark manifests:

```bash
python -m evalarium.experimental.gabriel.shared.validation
```

Skill catalog, download, and session install live in
[`../skills/`](../skills/).
