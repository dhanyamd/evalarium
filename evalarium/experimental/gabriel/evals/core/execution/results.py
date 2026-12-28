"""Receipt conversion for one evaluation execution result."""

from __future__ import annotations

from evalarium.experimental.gabriel.evals.core.evidence.receipts import RunReceipt
from evalarium.experimental.gabriel.evals.core.execution.contracts import (
    ExecutionResult,
)


def normalize_execution_result(value: ExecutionResult | RunReceipt) -> ExecutionResult:
    """Accept either an execution result or a receipt from a native executor.

    Args:
      value: The executor's return value.

    Returns:
      result: The execution result.

    """
    if isinstance(value, RunReceipt):
        return ExecutionResult.from_receipt(value)
    return value


__all__ = ["normalize_execution_result"]
