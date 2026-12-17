from __future__ import annotations

import time
import typing

import digitalhub as dh
import requests
from digitalhub.utils.exceptions import ClientError

if typing.TYPE_CHECKING:
    from digitalhub.entities.run._base.entity import Run, ServeRun

RETRY_INTERVAL = 5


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
