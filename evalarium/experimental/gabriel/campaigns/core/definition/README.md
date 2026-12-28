# Campaign definitions

This directory describes a campaign before it runs.

It contains the typed Configgle `Campaign` definition. It does not launch a
campaign or record its results.

The basic flow is:

```text
catalog campaign factory
    → evaluation attaches the campaign
    → evaluation launch
    → campaign execution
```

Configgle gives these definitions typed fields, defaults, overrides, and
finalization.

## Files

`campaign.py` defines `Campaign`.

`Campaign.Config` has:

- `name`
- `prompt`
- `skills`
- `input_manifest`

`Campaign.Config.prompt` uses the generic `Prompt` type from
[`../../../shared/prompts/definition/`](../../../shared/prompts/definition/).

Concrete factories live in [`../../catalog/`](../../catalog/). Each factory
returns one `Campaign.Config`.

Runtime settings live in the shared [`shared/runtime/definition/`](../../../shared/runtime/definition/) package.
They are separate because evaluations and launchers own them.

## Tests

```text
campaign.py       → campaign_test.py
```

The tests describe the rules that the definition must enforce.

## Where to go next

Read [`campaign.py`](campaign.py) to see the main definition.

Then read [`../../../shared/runtime/`](../../../shared/runtime/) to see how local execution is
configured.

Read [`../execution/`](../execution/) to see the KnowOp campaign backend.

Read [`../../../evals/core/`](../../../evals/core/) to see evaluation launch
and the local control receipt. Scientific history is recorded by Sagent in
Trackinizer.
