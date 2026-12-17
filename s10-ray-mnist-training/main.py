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
f_src = str(BASE_DIR / "src" / "ray_train.py")
logger = configure_logging(__name__)


def main() -> None:
    """
    Build a Ray function and train ResNet18 on FashionMNIST on two workers.
    """
    project = dh.get_or_create_project(p_name)
    project.share("*")

    func = project.new_function(
        name="ray-training",
        kind="ray",
        requirements=["torch==2.2.2", "torchvision==0.17.2", "numpy==1.24.1"],
        code_src=f_src,
        handler="ray_handler",
    )
    check_completed(func.run(action="build", wait=True))

    run = check_completed(
        func.run(
            action="job",
            replicas=2,
            min_replicas=2,
            max_replicas=2,
            parameters={"epochs": 1},
            volumes=[
                {
                    "name": "data",
                    "mount_path": "/data",
                    "volume_type": "persistent_volume_claim",
                    "spec": {"size": "1Gi"},
                }
            ],
            wait=True,
        )
    )
    logger.info("Ray job %s completed", run.key)


if __name__ == "__main__":
    main()
