# Evaluation execution

This directory runs a made evaluation. It contains the batch runner, the
prepared run handoff, the CLI launcher, local runtime overlays, the
Trackinizer lifecycle, execution results, and `BenchmarkRunExecutor`.

The `Evaluation` Configgle definition lives in [`../definition/`](../definition/).

Campaign and benchmark implementations remain owned by their respective cores.

## Files

| File | Responsibility |
| --- | --- |
| [`contracts.py`](contracts.py) | `PreparedRun`, `ExecutionResult`, `Executor`, and `Collector` |
| [`evaluation.py`](evaluation.py) | Run one made evaluation and write the receipt |
| [`prepared_run.py`](prepared_run.py) | Helpers that build one `PreparedRun` |
| [`runner.py`](runner.py) | `EvaluationRunner`: sequence complete configs and repetitions |
| [`launch.py`](launch.py) | CLI launcher for evaluation factories |
| [`local_apply.py`](local_apply.py) | Per-evaluation local runtime path overlay |
| [`benchmark.py`](benchmark.py) | `BenchmarkRunExecutor` |
| [`trackinizer_phases.py`](trackinizer_phases.py) | Trackinizer lifecycle around a Sagent run |
| [`native_runtime.py`](native_runtime.py) | Git revision and capability checks |
| [`results.py`](results.py) | Receipt conversion for `ExecutionResult` |

## How a run flows

```text
Evaluation.Config
  → launch.py resolves the factory and local runtime
  → run_evaluation()
  → PreparedRun
  → Trackinizer lifecycle
  → campaign executor and/or BenchmarkRunExecutor
  → collector
  → RunReceipt
```

```bash
python -m evalarium.experimental.gabriel.evals.core.execution
```
