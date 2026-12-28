# Campaign adapters

Adapters translate Evalarium requests into native tools. They do not reimplement
those tools.

The primary campaign adapters are:

```text
Evalarium evaluation → KnowOp → Sagent session
```

The agent may then use PriML, Trackinizer, or other native tools. The adapters
below support that campaign boundary and preserve native ownership.

- `knowop/session.py` binds KnowOp's CLI: launch argv, status, journal download,
  stop, and a managed host connection.
- `knowop/run.py` sequences launch retry, first prompt, wait, and timeout stop.
- `trackinizer/send.py` delivers the first session prompt through `trax send`.
- `trackinizer/environment.py` coordinates Trackinizer setup, inspection,
  restoration, and artifact collection for a Sagent evaluation that names a graph.
- `trackinizer/deployment.py` starts and stops the local Trackinizer process.

Native implementations remain in their owning repositories. Evaluation-specific
collectors belong under the evaluation that uses them.
