from digitalhub_runtime_hera.dsl import step
from hera.workflows import DAG, Workflow


def pipeline():
    with Workflow(entrypoint="dag") as w, DAG(name="dag"):
        B = step(
            template={"action": "job", "resources": {"cpu": "2", "mem": "4Gi"}},
            function="train-time-series-model",
            outputs=["model"],
        )
        C = step(
            template={
                "action": "serve",
                "init_parameters": {"model_key": "{{inputs.parameters.model}}"},
            },
            function="serve-time-series-model",
            inputs={"model": B.get_parameter("model")},
        )
        B >> C
    return w
