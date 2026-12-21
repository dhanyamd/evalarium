from types import SimpleNamespace

import pytest

from evalarium.campaigns.core.runtime.preflight import (
    DeploymentPreflightError,
    validate_knowop_topology,
)


def test_remote_execution_rejects_local_checkout(tmp_path):
    runtime = SimpleNamespace(values={"knowop_host": "remote"}, session_environment={})
    with pytest.raises(DeploymentPreflightError, match="host-side cwd"):
        validate_knowop_topology(runtime=runtime, target=None)


def test_remote_execution_rejects_loopback_trackinizer():
    runtime = SimpleNamespace(
        values={"knowop_host": "remote", "knowop_remote_cwd": "/workspace/campaign"},
        session_environment={},
    )
    target = SimpleNamespace(endpoint_url=lambda: "http://127.0.0.1:8765")
    with pytest.raises(DeploymentPreflightError, match="loopback URL"):
        validate_knowop_topology(runtime=runtime, target=target)


def test_local_execution_allows_local_checkout_and_loopback():
    runtime = SimpleNamespace(values={"cwd": "/does/not/exist"}, session_environment={})
    target = SimpleNamespace(endpoint_url=lambda: "http://127.0.0.1:8765")
    validate_knowop_topology(runtime=runtime, target=target)


def test_colocated_host_allows_shared_filesystem_and_loopback():
    runtime = SimpleNamespace(
        values={
            "knowop_host": "local-host",
            "knowop_remote_cwd": "/home/g/rekursiv/rekursiv",
            "knowop_filesystem_scope": "shared",
            "knowop_network_scope": "loopback",
        },
        session_environment={"CAMPAIGN_CONTEXT": "/home/g/context.md"},
    )
    target = SimpleNamespace(endpoint_url=lambda: "http://127.0.0.1:8891")
    validate_knowop_topology(runtime=runtime, target=target)
