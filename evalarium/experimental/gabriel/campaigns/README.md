# Campaigns

`core/` contains reusable campaign mechanics. Concrete campaigns live under
`catalog/`, so the core remains easy to find as the catalog grows.

A campaign is a reusable autonomous procedure: a name, prompt, optional skills,
and an optional input manifest. An evaluation attaches a campaign and launches
it. A campaign package does not launch itself.

## Layout

```text
campaigns/
  core/                    # Shared foundation (zero imports from concrete campaigns)
    definition/            # Campaign Configgle type
    execution/inputs.py    # Campaign input recipe files and prompt text
    execution/executor.py  # KnowOp executor for Sagent evaluations
    execution/adapters/    # Thin bridges to KnowOp and Trackinizer
  catalog/                 # Concrete campaigns
```

Concrete campaigns can later be promoted to a stable package after their
interfaces have settled.

## Design rule

- **Campaign type** → `core/definition/`.
- **Concrete campaign factories** → `catalog/<name>/campaign.py`.
- **Campaign prompt and optional input contract** → `catalog/<name>/prompts/` and `inputs/`.
- **Execution mechanics** → plain Python under `core/execution/` and `core/execution/adapters/`.
- **A/B comparisons** belong in `evals/`, not in this directory.
- **Runtime configuration** belongs in the shared `shared/runtime/` package, not in
  campaign definitions.

## Quick checks

```bash
python -m evalarium.experimental.gabriel.shared.validation
pytest evalarium/experimental/gabriel/campaigns
```
