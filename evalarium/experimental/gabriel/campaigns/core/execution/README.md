# Campaign execution

This package is the campaign backend for a Sagent evaluation.

The normal path is:

```text
Evaluation
    → KnowOp
    → Sagent
    → native research tools
    → artifacts and evidence
    → ExecutionResult
    → Evaluation receipt
```

Evalarium owns the evaluation protocol. It selects the campaign, workload,
runtime, and collector.

KnowOp owns session submission and host placement. Sagent owns the agent loop.
The agent may use PriML, Trackinizer, or other tools during the campaign. Those
repositories remain the owners of their own behavior.

## Files

`inputs.py` lists the campaign input recipe files and reads them as prompt text.

`executor.py` submits the KnowOp Sagent session and returns an
`ExecutionResult`. A remote host session needs an explicit host-side cwd.
`run_evaluation()` owns the Trackinizer lifecycle and writes the local receipt.

### `adapters/`

Thin boundaries to native tools.

- `adapters/knowop/session.py` binds KnowOp's CLI and host connection.
- `adapters/knowop/run.py` sequences launch, first prompt, wait, and timeout stop.
- `adapters/trackinizer/send.py` delivers the first session prompt through `trax send`.
- `adapters/trackinizer/environment.py` coordinates Trackinizer setup, inspection, and evidence collection.
- `adapters/trackinizer/deployment.py` starts and stops a local Trackinizer server.

Evaluation launch, receipts, and run results live in
[`../../../evals/core/`](../../../evals/core/).

## Ownership rule

Execution coordinates native systems. It must not reimplement them.

PriML owns ML experiment semantics. Trackinizer owns graph and evidence
semantics. Sagent owns agent behavior and records scientific history in
Trackinizer, including the outer Evalarium campaign or evaluation. KnowOp owns
session transport. Evalarium keeps a local control receipt for launch,
measurement, and comparison.
