# Campaign core

`evalarium.experimental.gabriel.campaigns.core` is the shared, domain-neutral
campaign package. It defines the `Campaign` type and the KnowOp/Trackinizer
backend used when an evaluation starts Sagent.

Concrete campaigns live in [`../catalog/`](../catalog/).
Comparison protocols live in [`../../evals/`](../../evals/).
Native implementations stay in their owning repositories.

The evaluation composition and launch boundary lives in
[`../../evals/core/`](../../evals/core/). Campaign core owns campaign mechanics
and native adapters. It does not own benchmark or evaluation composition,
launch, or receipts.

## Subpackages

| Package | Responsibility |
| --- | --- |
| [`definition/`](definition/) | Typed `configgle.Fig` definition for `Campaign`. |
| [`execution/`](execution/README.md) | KnowOp executor, campaign inputs, and native adapters. |
| [`execution/adapters/`](execution/adapters/README.md) | Thin bridges used by campaign execution, including KnowOp and Trackinizer. |

Campaign core has no launch CLI. Evaluation launch is:

```bash
python -m evalarium.experimental.gabriel.evals.core.execution
```

## How a campaign is used

```text
catalog campaign.py
  → evaluation experiments.py attaches the campaign
  → evals/core/execution/launch.py resolves Evaluation.Config
  → launch.py binds runtime.local.json when --local-runtime is set
  → run_evaluation() checks native runtimes and builds the prepared run
  → pre-session Trackinizer lifecycle
  → campaigns/core/execution/executor.py submits the KnowOp session
  → Sagent runs the evaluation prompt
  → post-session Trackinizer lifecycle
  → optional benchmarks and collector
  → run_evaluation() writes the local RunReceipt
```

Sagent records scientific history in Trackinizer. Evalarium keeps the local
control receipt.

## Quick checks

```bash
python -m evalarium.experimental.gabriel.shared.validation
```

Generic prompt types, rendering, and shared markdown blocks live under
[`../../shared/prompts/`](../../shared/prompts/). Campaign catalogs own
campaign-specific prompt wording.
