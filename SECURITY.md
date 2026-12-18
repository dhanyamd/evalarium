# Security Policy

## Why this file exists

evalarium runs agents against benchmark tasks. A task can execute code an
agent wrote, download datasets, and call model providers with your
credentials. Some of these paths can run untrusted code, leak secrets, or
reach attacker-chosen hosts. Security reports need a private path so exploit
details are not published before review.

## Reporting a vulnerability

Please report suspected security vulnerabilities privately by emailing hello@rekursiv.ai.

Include:

- Affected version or commit.
- Steps to reproduce.
- Expected impact.
- Any suggested mitigation.

Please do not open public issues for vulnerabilities until we have investigated and coordinated disclosure.

## Scope

Security reports are especially useful for:

- Agent-written or task-supplied code escaping the directory or process a
  task runs it in.
- Credentials or API keys written to logs, artifacts, or results.
- Unsafe handling of downloaded datasets, checkpoints, or archives,
  including path traversal and unsafe deserialization.
- Dependency or packaging issues that affect installed users.
- Supply-chain concerns in the published wheel or its dependency set.
