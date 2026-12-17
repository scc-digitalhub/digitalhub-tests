from __future__ import annotations

import os
import sys
import time
import typing
from pathlib import Path

import digitalhub as dh

if typing.TYPE_CHECKING:
    from digitalhub.entities.run._base.entity import Run

sys.path.append(str(Path(__file__).resolve().parents[1]))
from checks import check_completed
from logging_utils import configure_logging

p_name = os.environ.get("PROJECT_NAME_TEST", "digitalhub-tests")
BASE_DIR = (Path(__file__).parent).relative_to(Path.cwd())
requirements = str(BASE_DIR / "requirements.txt")
client_src = str(BASE_DIR / "src" / "client.py")
server_src = str(BASE_DIR / "src" / "server.py")
logger = configure_logging(__name__)
CLIENTS = 3
TRAIN_TIMEOUT = 900


def wait_superlink(run: Run, timeout: float = 300) -> str:
    """Return the host of the superlink once Core publishes the server service."""
    deadline = time.monotonic() + timeout
    while True:
        service = getattr(run.refresh().status, "service", None)
        if service is not None:
            return service["url"].split(":")[0]
        if run.status.state in ("ERROR", "STOPPED") or time.monotonic() > deadline:
            raise RuntimeError(
                f"Run {run.key} has no service, state {run.status.state}: "
                f"{run.status.message}"
            )
        time.sleep(5)


def main() -> None:
    """
    Deploy a Flower server and three clients, then train an app on them.
    """
    project = dh.get_or_create_project(p_name)
    project.share("*")

    server_func = project.new_function(
        name="my-flower-server",
        kind="flower-server",
        requirements=requirements,
    )
    client_func = project.new_function(
        name="my-flower-client",
        kind="flower-client",
        requirements=requirements,
    )
    app_func = project.new_function(
        name="my-flower-app",
        kind="flower-app",
        client_src=client_src,
        server_src=server_src,
        client_app="app",
        server_app="app",
    )
    check_completed(server_func.run(action="build", wait=True))
    check_completed(client_func.run(action="build", wait=True))

    deployed = [server_func.run(action="deploy", insecure=True)]
    try:
        host = wait_superlink(deployed[0])
        for partition in range(CLIENTS):
            deployed.append(
                client_func.run(
                    action="deploy",
                    superlink=f"{host}:9092",
                    node_config={
                        "partition-id": partition,
                        "num-partitions": CLIENTS,
                        "local-epochs": 2,
                    },
                )
            )
        app_run = app_func.run(
            "train",
            superlink=f"{host}:9093",
            parameters={"num-server-rounds": 3, "fraction-sample": 1.0},
        )
        check_completed(app_run.wait(timeout=TRAIN_TIMEOUT))
    finally:
        for run in deployed:
            dh.delete_run(run.key)
    logger.info("Flower app %s completed", app_run.key)


if __name__ == "__main__":
    main()
