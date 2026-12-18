from __future__ import annotations

import os
import sys
from pathlib import Path

import digitalhub as dh

sys.path.append(str(Path(__file__).resolve().parents[1]))
from checks import invoke_service
from logging_utils import configure_logging

p_name = os.environ.get("PROJECT_NAME_TEST", "digitalhub-tests")
profile = os.environ.get("LARGE_GPU_PROFILE", "1xa40-shared")
logger = configure_logging(__name__)

SERVED_MODEL = "test-model"


def main() -> None:
    """
    Serve a public Hugging Face instruction model with vLLM on a GPU and ask for a completion.
    """
    project = dh.get_or_create_project(p_name)
    project.share("*")

    base_model = project.new_model(
        name="base-model",
        kind="huggingface",
        path="hf://Qwen/Qwen2.5-7B-Instruct",
    )
    function = project.new_function(
        name="llama32-1b-v2",
        kind="vllmserve-text",
        model_name=SERVED_MODEL,
        url=base_model.key,
    )

    serve_run = function.run(
        "serve",
        profile=profile,
        args=["--gpu_memory_utilization", "0.95"],
        resources={"mem": "24Gi", "disk": "20Gi"},
    )
    try:
        result = invoke_service(
            serve_run,
            timeout=1800,
            path="/v1/completions",
            json={"model": SERVED_MODEL, "prompt": "Describe MLOPs"},
        )
    finally:
        dh.delete_run(serve_run.key)
    logger.info("Response %s: %s", result.status_code, result.text)
    result.raise_for_status()

    if not result.json()["choices"][0]["text"].strip():
        raise RuntimeError("The completion is empty")


if __name__ == "__main__":
    main()
