from __future__ import annotations

import os
import sys
import typing
from pathlib import Path

import digitalhub as dh
import pandas as pd

if typing.TYPE_CHECKING:
    from digitalhub_runtime_python.entities.run.python_serve.entity import (
        RunPythonRunServe,
    )

sys.path.append(str(Path(__file__).resolve().parents[1]))
from checks import check_completed, invoke_service
from logging_utils import configure_logging

p_name = os.environ.get("PROJECT_NAME_TEST", "digitalhub-tests")
py_ver = "PYTHON3_10"
BASE_DIR = (Path(__file__).parent).relative_to(Path.cwd())
f_src = str(BASE_DIR / "src" / "functions.py")
w_src = str(BASE_DIR / "src" / "pipeline.py")
requirements = str(BASE_DIR / "requirements.txt")
logger = configure_logging(__name__)

# Air Passengers, January 1959 to December 1960
PASSENGERS = [
    360, 342, 406, 396, 420, 472, 548, 559, 463, 407, 362, 405,
    417, 391, 419, 461, 472, 535, 622, 606, 508, 461, 390, 432,
]  # fmt: skip


def main() -> None:
    """
    Build the darts image, train and serve with a pipeline, then call the service.
    """
    project = dh.get_or_create_project(p_name)
    project.share("*")

    build_func = project.new_function(
        name="build-function-darts",
        kind="python",
        python_version=py_ver,
        code="# Placeholder",
        handler="placeholder",
        requirements=requirements,
    )
    check_completed(build_func.run("build", wait=True))
    build_func.refresh()

    _ = project.new_function(
        name="train-time-series-model",
        kind="python",
        python_version=py_ver,
        code_src=f_src,
        handler="train_model",
        image=build_func.spec.image,
    )
    serve_func = project.new_function(
        name="serve-time-series-model",
        kind="python",
        python_version=py_ver,
        code_src=f_src,
        handler="serve_predictions",
        init_function="init_context",
        image=build_func.spec.image,
    )

    workflow = project.new_workflow(
        name="time-series-pipeline",
        kind="hera",
        code_src=w_src,
        handler="pipeline",
    )
    check_completed(workflow.run("build", wait=True))
    check_completed(workflow.run("pipeline", wait=True))

    months = pd.date_range("1959-01-01", periods=len(PASSENGERS), freq="MS")
    inputs = [
        {"value": float(value), "date": month.timestamp() * 1000}
        for value, month in zip(PASSENGERS, months, strict=True)
    ]
    serve_run: RunPythonRunServe = serve_func.list_runs()[0]
    try:
        result = invoke_service(serve_run, json={"inference_input": inputs})
    finally:
        dh.delete_run(serve_run.key)
    logger.info("Response %s: %s", result.status_code, result.text)
    result.raise_for_status()


if __name__ == "__main__":
    main()
