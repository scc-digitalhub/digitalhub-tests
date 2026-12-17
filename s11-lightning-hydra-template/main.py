from __future__ import annotations

import os
import sys
from pathlib import Path

import digitalhub as dh

sys.path.append(str(Path(__file__).resolve().parents[1]))
from checks import check_completed
from logging_utils import configure_logging

p_name = os.environ.get("PROJECT_NAME_TEST", "digitalhub-tests")
BASE_DIR = (Path(__file__).parent).relative_to(Path.cwd())
logger = configure_logging(__name__)


def main() -> None:
    """
    Upload this folder as source and run a Hydra HPO with two Optuna trials.
    """
    project = dh.get_or_create_project(p_name)
    project.share("*")

    func = project.new_function(
        "lightning-hpo",
        kind="hydra",
        code_src=str(BASE_DIR),
        handler="src.train_dh:main",
        init_function="init",
        complete_function="complete",
        config_path="configs",
        python_version="PYTHON3_13",
        requirements=[
            "torch>=2.0.0",
            "torchvision>=0.15.0",
            "lightning>=2.0.0",
            "torchmetrics>=0.11.4",
            "hydra-colorlog==1.2.0",
            "hydra-optuna-sweeper==1.2.0",
            "SQLAlchemy==1.4.46",
            "rootutils",
        ],
    )
    check_completed(func.run(action="build", wait=True))

    run = check_completed(
        func.run(
            action="job",
            parameters={
                "trainer.max_epochs": 1,
                "hparams_search": "mnist_optuna",
                "hydra.sweeper.n_trials": 2,
                "hydra.sweeper.storage": "sqlite:///hpo.db",
                "hydra.sweeper.study_name": "hpo",
                "hydra.sweep.dir": "./hpo_results",
            },
            workers=5,
            wait=True,
        )
    )
    logger.info("Hydra job %s completed", run.key)


if __name__ == "__main__":
    main()
