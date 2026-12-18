from __future__ import annotations

import time
import typing

import digitalhub as dh
import requests
from digitalhub.utils.exceptions import ClientError, EntityNotExistsError

if typing.TYPE_CHECKING:
    from digitalhub.entities._base.entity.entity import PersistedEntity
    from digitalhub.entities.run._base.entity import Run, ServeRun

RETRY_INTERVAL = 5
DELETE_POLL_INTERVAL = 1


def check_completed(run: Run) -> Run:
    """Return the run if it ended COMPLETED, else raise with its state and message."""
    if run.status.state != "COMPLETED":
        raise RuntimeError(
            f"Run {run.key} ended {run.status.state}: {run.status.message}"
        )
    return run


def invoke_service(run: ServeRun, timeout: float = 300, **kwargs) -> requests.Response:
    """
    Wait for the service of a serve run and call it, again while it is unreachable or answers
    with a server error, for up to ``timeout`` seconds; return the last response.

    The run is read again before each call, because invoke() remembers whether the service
    answered directly at the first call, and a service that is still starting does not.
    """
    deadline = time.monotonic() + timeout
    run.wait(timeout=timeout)
    while True:
        try:
            response = dh.get_run(run.key).invoke(**kwargs)
            if response.status_code < 500 or time.monotonic() > deadline:
                return response
        except (requests.ConnectionError, ClientError):
            if time.monotonic() > deadline:
                raise
        time.sleep(RETRY_INTERVAL)


def wait_deleted(*entities: PersistedEntity, timeout: float = 300) -> None:
    """
    Wait until Core has removed the entities, for up to ``timeout`` seconds in all.

    Core answers a DELETE at once and removes the entity later: until then the entity reads
    as DELETING, or as ERROR if the deletion failed, which raises.
    """
    deadline = time.monotonic() + timeout
    for entity in entities:
        while True:
            try:
                entity.refresh()
            except EntityNotExistsError:
                break
            if entity.status.state == "ERROR":
                raise RuntimeError(
                    f"Deletion of {entity.key} failed: {entity.status.message}"
                )
            if time.monotonic() > deadline:
                raise TimeoutError(
                    f"{entity.key} still {entity.status.state} after {timeout} seconds"
                )
            time.sleep(DELETE_POLL_INTERVAL)
