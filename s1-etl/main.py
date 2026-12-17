from __future__ import annotations

import os
import sys
import typing
from pathlib import Path

import digitalhub as dh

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
logger = configure_logging(__name__)


def main() -> None:
    """
    Run a test pipeline.
    """
    project = dh.get_or_create_project(p_name)
    project.share("*")

    url = "https://opendata.comune.bologna.it/api/explore/v2.1/catalog/datasets/rilevazione-flusso-veicoli-tramite-spire-anno-2023/exports/csv?limit=10000&lang=it&timezone=Europe%2FRome&use_labels=true&delimiter=%3B"
    di = project.new_dataitem(
        name="url-data-item",
        kind="table",
        path=url,
    )
    _ = project.new_function(
        name="download-data",
        kind="python",
        python_version=py_ver,
        code_src=f_src,
        handler="downloader",
    )
    _ = project.new_function(
        name="process-spire",
        kind="python",
        python_version=py_ver,
        code_src=f_src,
        handler="process_spire",
    )
    _ = project.new_function(
        name="process-measures",
        kind="python",
        python_version=py_ver,
        code_src=f_src,
        handler="process_measures",
    )
    serve_func = project.new_function(
        name="api",
        kind="python",
        python_version=py_ver,
        code_src=f_src,
        handler="serve",
        init_function="init_context",
    )
    workflow = project.new_workflow(
        name="etl-pipeline",
        kind="hera",
        code_src=w_src,
        handler="pipeline",
    )
    check_completed(workflow.run("build", wait=True))
    check_completed(
        workflow.run(
            "pipeline",
            parameters={"url": di.key},
            wait=True,
        )
    )

    serve_func.refresh()
    serve_run: RunPythonRunServe = serve_func.list_runs()[0]
    try:
        result = invoke_service(serve_run, params={"page": 5, "size": 10})
    finally:
        dh.delete_run(serve_run.key)
    logger.info("Response %s: %s", result.status_code, result.text)
    result.raise_for_status()


if __name__ == "__main__":
    main()
