# Oscillator campaign

This campaign asks a Sagent swarm to improve PriML's native Oscillator
workload. Oscillator is a forecasting task: each sample is a motion
trajectory, and the cheap simulator is missing part of the restoring
force. PriML owns the data, training, scoring, and result artifacts.

The swarm inspects the Trackinizer graph, picks a parent recipe, proposes
one real child change with a prediction, runs that child through PriML,
and records the attempt. A seed-only repeat of an existing recipe is not
a new idea. Invented Configgle fields, changed scoring, and scores
without a native result artifact are forbidden.

## What a run does

1. An evaluation attaches this campaign and starts Sagent through KnowOp.
2. Sagent reads the campaign prompt and the skills launch provided,
   including `evalarium-record` and the native Trax and PriML skills.
3. The swarm runs PriML Oscillator children under the evaluation budget.
4. Each attempt is recorded as a native Trackinizer Experiment and linked
   to the outer Evalarium campaign Experiment.
5. PriML metrics stay in the native result files. The campaign does not
   invent scores.

This package does not launch a swarm by itself. An evaluation supplies
the budget, model, KnowOp session, and Trackinizer graph.
The shareable WeSearch example attaches this campaign in its
[`oscillator` evaluation](../../../evals/catalog/wesearch_example/README.md).

## Operator inputs

The operator supplies these through the local runtime manifest:

- a connected KnowOp host
- a Trackinizer graph for the campaign

The campaign prompt names `{{TRAX_EXECUTABLE}}`. Evaluation prepared-run
building fills that from the Trackinizer graph. Sagent runs PriML through
the `priml` skill.

## Package contents

- [`prompts/campaign.md`](prompts/campaign.md) is the swarm objective and
  operating contract.
- [`campaign.py`](campaign.py) is the Configgle factory for this campaign.

Validate the package without launching a swarm:

```bash
python -m evalarium.experimental.gabriel.shared.validation
```
