from __future__ import annotations

import os
import sys
from pathlib import Path

import digitalhub as dh

sys.path.append(str(Path(__file__).resolve().parents[1]))
from checks import invoke_service
from logging_utils import configure_logging

p_name = os.environ.get("PROJECT_NAME_TEST", "digitalhub-tests")
profile = os.environ.get("GPU_PROFILE", "1xrtx5000")
logger = configure_logging(__name__)

SENTENCES = ["Hello, my dog is cute", "I am feeling sad"]
EXPECTED_LABELS = ["positive", "negative"]


def main() -> None:
    """
    Serve a public Hugging Face sentiment model with vLLM on a GPU and classify two sentences.
    """
    project = dh.get_or_create_project(p_name)
    project.share("*")

    model = project.new_model(
        name="sentiment-model",
        kind="huggingface",
        path="hf://cardiffnlp/twitter-roberta-base-sentiment-latest",
    )
    function = project.new_function(
        name="sentiment-classifier",
        kind="vllmserve-text",
        image="vllm/vllm-openai:v0.32.0",
        model_name=model.name,
        url=model.key,
    )

    serve_run = function.run("serve", profile=profile)
    try:
        result = invoke_service(
            serve_run,
            timeout=1200,
            path="/classify",
            json={"model": model.name, "input": SENTENCES},
        )
    finally:
        dh.delete_run(serve_run.key)
    logger.info("Response %s: %s", result.status_code, result.text)
    result.raise_for_status()

    labels = [item["label"] for item in result.json()["data"]]
    if labels != EXPECTED_LABELS:
        raise RuntimeError(f"Expected labels {EXPECTED_LABELS}, got {labels}")


if __name__ == "__main__":
    main()
