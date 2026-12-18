# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0
"""
Unit tests for the log and register functions of artifacts, dataitems and models
"""

from __future__ import annotations

import typing
from pathlib import Path

import digitalhub as dh
import pandas as pd
import polars as pl

from checks import wait_deleted

if typing.TYPE_CHECKING:
    from collections.abc import Callable

    from digitalhub.entities.project._base.entity import Project

DATA_DIR = Path(__file__).parent / "data"


class TestLogCRUD:
    def __init__(self, project: Project):
        self.project = project
        self.path = str(DATA_DIR / "sample.csv")
        self.dfpl = pl.read_csv(self.path)
        self.dfpd = pd.read_csv(self.path)
        self.cr_path = str(DATA_DIR / "croissant" / "metadata.json")

    def cleanup(self) -> None:
        """Delete every version of the artifacts, dataitems and models of the project."""
        artifacts = dh.list_artifacts(self.project.name, versions="all")
        for obj in artifacts:
            dh.delete_artifact(obj.key, cascade=False)
        dataitems = dh.list_dataitems(self.project.name, versions="all")
        for obj in dataitems:
            dh.delete_dataitem(obj.key, cascade=False)
        models = dh.list_models(self.project.name, versions="all")
        for obj in models:
            dh.delete_model(obj.key, cascade=False)
        wait_deleted(*artifacts, *dataitems, *models)

    def _check_and_delete(
        self,
        name: str,
        get_versions_fn: Callable,
        delete_fn: Callable,
        expected_versions: int,
    ) -> None:
        versions = get_versions_fn(name, project=self.project.name)
        assert len(versions) == expected_versions
        delete_fn(name, delete_all_versions=True, cascade=False)
        wait_deleted(*versions)

    def test_log_methods(self):
        """Log from dh and from the project with each log function."""
        artifact_kwargs = {
            "source": self.path,
            "description": "Test artifact",
            "labels": ["test", "artifact"],
        }
        dataitem_kwargs = {
            "description": "Test dataitem",
            "labels": ["test", "dataitem"],
        }
        model_kwargs = {
            "source": self.path,
            "description": "Test model",
            "labels": ["test", "model"],
        }

        artifact = (dh.get_artifact_versions, self.project.delete_artifact)
        dataitem = (dh.get_dataitem_versions, self.project.delete_dataitem)
        model = (dh.get_model_versions, self.project.delete_model)
        log_methods = [
            (
                "artifact",
                dh.log_artifact,
                self.project.log_artifact,
                artifact,
                [artifact_kwargs] * 2,
            ),
            (
                "table",
                dh.log_table,
                self.project.log_table,
                dataitem,
                [
                    {"source": self.path, **dataitem_kwargs},
                    {"data": self.dfpl, **dataitem_kwargs},
                    {"data": self.dfpd, **dataitem_kwargs},
                ],
            ),
            (
                "dataitem",
                dh.log_dataitem,
                self.project.log_dataitem,
                dataitem,
                [{"source": self.path, **dataitem_kwargs}],
            ),
            (
                "croissant",
                dh.log_croissant,
                self.project.log_croissant,
                dataitem,
                [{"source": self.cr_path, **dataitem_kwargs}],
            ),
            ("model", dh.log_model, self.project.log_model, model, [model_kwargs] * 2),
            (
                "sklearn",
                dh.log_sklearn,
                self.project.log_sklearn,
                model,
                [model_kwargs],
            ),
            ("mlflow", dh.log_mlflow, self.project.log_mlflow, model, [model_kwargs]),
            ("onnx", dh.log_onnx, self.project.log_onnx, model, [model_kwargs]),
            ("tflite", dh.log_tflite, self.project.log_tflite, model, [model_kwargs]),
            ("tvm-ir", dh.log_tvm_ir, self.project.log_tvm_ir, model, [model_kwargs]),
            ("tvm-so", dh.log_tvm_so, self.project.log_tvm_so, model, [model_kwargs]),
        ]

        for kind, log_fn, project_log_fn, entity, kwargs_list in log_methods:
            name = f"test-{kind}"
            for kwargs in kwargs_list:
                log_fn(self.project.name, name=name, **kwargs)
                project_log_fn(name=name, **kwargs)
            self._check_and_delete(name, *entity, 2 * len(kwargs_list))

    def test_register_methods(self):
        """Register from dh and from the project with each register function."""
        artifact = (dh.get_artifact_versions, self.project.delete_artifact)
        dataitem = (dh.get_dataitem_versions, self.project.delete_dataitem)
        model = (dh.get_model_versions, self.project.delete_model)
        register_methods = [
            (
                "artifact",
                dh.register_artifact,
                self.project.register_artifact,
                artifact,
                self.path,
            ),
            (
                "dataitem",
                dh.register_dataitem,
                self.project.register_dataitem,
                dataitem,
                self.path,
            ),
            (
                "table",
                dh.register_table,
                self.project.register_table,
                dataitem,
                self.path,
            ),
            (
                "croissant",
                dh.register_croissant,
                self.project.register_croissant,
                dataitem,
                self.cr_path,
            ),
            ("model", dh.register_model, self.project.register_model, model, self.path),
            (
                "mlflow",
                dh.register_mlflow,
                self.project.register_mlflow,
                model,
                self.path,
            ),
            (
                "sklearn",
                dh.register_sklearn,
                self.project.register_sklearn,
                model,
                self.path,
            ),
            (
                "huggingface",
                dh.register_huggingface,
                self.project.register_huggingface,
                model,
                "hf://myorg/textclassifier",
            ),
            ("onnx", dh.register_onnx, self.project.register_onnx, model, self.path),
            (
                "tflite",
                dh.register_tflite,
                self.project.register_tflite,
                model,
                self.path,
            ),
            (
                "tvm-ir",
                dh.register_tvm_ir,
                self.project.register_tvm_ir,
                model,
                self.path,
            ),
            (
                "tvm-so",
                dh.register_tvm_so,
                self.project.register_tvm_so,
                model,
                self.path,
            ),
            (
                "ollama",
                dh.register_ollama,
                self.project.register_ollama,
                model,
                "ollama://llama3:latest",
            ),
        ]

        for kind, register_fn, project_register_fn, entity, source in register_methods:
            name = f"test-{kind}"
            register_fn(self.project.name, source=source, name=name)
            project_register_fn(source=source, name=name)
            self._check_and_delete(name, *entity, 2)

    def test_drop_existing(self):
        """Log twice, then log with drop_existing: the two versions go and one stays."""
        entities = [
            (
                "test-dataitem",
                self.project.log_dataitem,
                dh.get_dataitem_versions,
                self.project.delete_dataitem,
            ),
            (
                "test-artifact",
                self.project.log_artifact,
                dh.get_artifact_versions,
                self.project.delete_artifact,
            ),
            (
                "test-model",
                self.project.log_model,
                dh.get_model_versions,
                self.project.delete_model,
            ),
        ]

        for name, log_fn, get_versions_fn, delete_fn in entities:
            log_fn(source=self.path, name=name)
            log_fn(source=self.path, name=name)
            dropped = get_versions_fn(name, project=self.project.name)
            assert len(dropped) == 2
            log_fn(source=self.path, name=name, drop_existing=True)
            wait_deleted(*dropped)
            self._check_and_delete(name, get_versions_fn, delete_fn, 1)
