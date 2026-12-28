from evalarium.experimental.gabriel.shared.runtime.definition.trackinizer_deployment import (
    TrackinizerDeployment,
)


def test_deployment_keeps_declared_fields() -> None:
    config = TrackinizerDeployment.Config()
    config.url = "http://127.0.0.1:8892"
    config.start_server = True
    config.isolate_datadir_per_run = True

    deployment = config.make()

    assert deployment.url == "http://127.0.0.1:8892"
    assert deployment.start_server
    assert deployment.isolate_datadir_per_run


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
