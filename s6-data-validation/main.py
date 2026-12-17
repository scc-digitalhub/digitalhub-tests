from __future__ import annotations

import os
import sys
import time
import typing
from pathlib import Path

import digitalhub as dh

if typing.TYPE_CHECKING:
    from digitalhub.entities.function._base.entity import Function
    from digitalhub.entities.run._base.entity import Run

sys.path.append(str(Path(__file__).resolve().parents[1]))
from checks import check_completed
from logging_utils import configure_logging

p_name = os.environ.get("PROJECT_NAME_TEST", "digitalhub-tests")
BASE_DIR = (Path(__file__).parent).relative_to(Path.cwd())
f_src = str(BASE_DIR / "src" / "functions.py")
logger = configure_logging(__name__)


def check_label(key: str, label: str) -> None:
    """Raise if the dataitem does not have the label the validation adds."""
    labels = dh.get_dataitem(key).metadata.labels or []
    if label not in labels:
        raise RuntimeError(f"Dataitem {key} has labels {labels}, expected {label}")


def wait_triggered_run(func: Function, key: str, timeout: float = 300) -> Run:
    """Return the job run of the function on the dataitem, waiting for the trigger to start it."""
    deadline = time.monotonic() + timeout
    while True:
        for run in func.list_runs(action="job"):
            if (run.spec.inputs or {}).get("di") == key:
                return run
        if time.monotonic() > deadline:
            raise TimeoutError(f"No run of {func.name} on {key} within {timeout}s")
        time.sleep(5)


def main() -> None:
    """
    Validate a CSV with a job, then another one with a lifecycle trigger.
    """
    project = dh.get_or_create_project(p_name)
    project.share("*")

    func = project.new_function(
        name="validate-csv",
        kind="python",
        python_version="PYTHON3_10",
        requirements=["frictionless==5.18.1"],
        code_src=f_src,
        handler="main",
    )
    check_completed(func.run(action="build", wait=True))

    invalid = project.log_table(
        name="data-invalid.csv",
        source=str(BASE_DIR / "data-invalid.csv"),
    )
    check_completed(func.run("job", inputs={"di": invalid.key}, wait=True))
    check_label(invalid.key, "INVALID")

    trigger = func.trigger(
        "job",
        "lifecycle",
        "csv-trigger",
        states=["READY"],
        key=f"store://{p_name}/dataitem/table/data-valid.csv",
        template={"inputs": {"di": "{{input.key}}"}},
    )
    try:
        valid = project.log_table(
            name="data-valid.csv",
            source=str(BASE_DIR / "data-valid.csv"),
        )
        run = wait_triggered_run(func, valid.key)
    finally:
        dh.delete_trigger(trigger.key)
    check_completed(run.wait())
    check_label(valid.key, "VALID")
    logger.info("Validation labels set by the job and by the trigger")


if __name__ == "__main__":
    main()
