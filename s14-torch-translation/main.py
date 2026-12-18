from __future__ import annotations

import os
import sys
from pathlib import Path

import digitalhub as dh

sys.path.append(str(Path(__file__).resolve().parents[1]))
from checks import check_completed
from logging_utils import configure_logging

p_name = os.environ.get("PROJECT_NAME_TEST", "digitalhub-tests")
profile = os.environ.get("GPU_PROFILE", "1xrtx5000")
BASE_DIR = (Path(__file__).parent).relative_to(Path.cwd())
data_dir = BASE_DIR / "data"
code_src = str(BASE_DIR / "translator")
logger = configure_logging(__name__)


def main() -> None:
    """
    Train a German to English translator on Multi30k for one epoch, on a GPU.
    """
    project = dh.get_or_create_project(p_name)
    project.share("*")

    train_data = project.log_artifact(
        name="train-data", source=str(data_dir / "training.tar.gz")
    )
    validation_data = project.log_artifact(
        name="validation-data", source=str(data_dir / "validation.tar.gz")
    )

    func = project.new_function(
        "train-translator",
        kind="python",
        python_version="PYTHON3_12",
        code_src=code_src,
        handler="wrapper:train",
        requirements=[
            "torch==2.3.0",
            "torchtext==0.18.0",
            "torchdata==0.9.0",
            "spacy==3.8.14",
            "portalocker==3.2.0",
            "click>=8.2.1",
        ],
    )
    check_completed(func.run("build", wait=True))

    run = func.run(
        "job",
        inputs={
            "training_data": train_data.key,
            "validation_data": validation_data.key,
        },
        parameters={"epochs": 1, "backend": "gpu"},
        envs=[{"name": "DHCORE_LOG_LEVEL", "value": "DEBUG"}],
        profile=profile,
        wait=True,
    )
    check_completed(run)
    logger.info("Translator trained by run %s", run.key)


if __name__ == "__main__":
    main()
