from __future__ import annotations

import os
import sys
from pathlib import Path

import digitalhub as dh

sys.path.append(str(Path(__file__).resolve().parents[1]))
from logging_utils import configure_logging

p_name = os.environ.get("PROJECT_NAME_TEST", "digitalhub-tests")
BASE_DIR = (Path(__file__).parent).relative_to(Path.cwd())
metadata = str(BASE_DIR / "data" / "croissant" / "metadata.json")
logger = configure_logging(__name__)
RECORDS = 10


def main() -> None:
    """
    Log a local Croissant dataset and read its records back.
    """
    project = dh.get_or_create_project(p_name)
    project.share("*")

    dataitem = project.log_croissant(
        name="local-croissant",
        source=metadata,
        drop_existing=True,
    )
    dataset = dataitem.as_dataset(overwrite=True)
    records = list(dataset.records(record_set="persons"))
    if len(records) != RECORDS:
        raise RuntimeError(
            f"Read {len(records)} records from {dataitem.key}, expected {RECORDS}"
        )
    logger.info("Read %s records, first: %s", len(records), records[0])


if __name__ == "__main__":
    main()
