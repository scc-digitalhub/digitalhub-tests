# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0
"""
CRUD tests of the entity types that the SDK handles in the same way.
"""

from __future__ import annotations

import typing
from pathlib import Path
from typing import Any, ClassVar

import digitalhub as dh
from digitalhub.entities.artifact._base.entity import Artifact
from digitalhub.entities.containerimage._base.entity import Containerimage
from digitalhub.entities.dataitem._base.entity import Dataitem
from digitalhub.entities.function._base.entity import Function
from digitalhub.entities.model._base.entity import Model
from digitalhub.entities.secret._base.entity import Secret
from digitalhub.entities.workflow._base.entity import Workflow

from checks import wait_deleted

if typing.TYPE_CHECKING:
    from digitalhub.entities._base.context.entity import ContextEntity
    from digitalhub.entities.project._base.entity import Project


class EntityCRUD:
    """Tests of the entity type ``ENTITY_TYPE``, with an entity for each of ``DICTS``."""

    ENTITY_TYPE: ClassVar[str]
    ENTITY_CLASS: ClassVar[type]
    DICTS: ClassVar[list[dict]]
    DELETE_KWARGS: ClassVar[dict] = {}
    LIST_ALL_KWARGS: ClassVar[dict] = {}

    def __init__(self, project: Project):
        self.project = project

    def _dh(self, name: str) -> Any:
        """The dh function ``name``, where ``{type}`` stands for the entity type."""
        return getattr(dh, name.format(type=self.ENTITY_TYPE))

    def _project(self, name: str) -> Any:
        """The project method ``name``, where ``{type}`` stands for the entity type."""
        return getattr(self.project, name.format(type=self.ENTITY_TYPE))

    def _new(self, d: dict, **kwargs) -> ContextEntity:
        obj = self._dh("new_{type}")(self.project.name, **d, **kwargs)
        assert isinstance(obj, self.ENTITY_CLASS)
        assert obj.name == d["name"]
        assert obj.kind == d.get("kind", self.ENTITY_TYPE)
        return obj

    def _list(self) -> list[ContextEntity]:
        return self._dh("list_{type}s")(self.project.name)

    def _delete(self, *objs: ContextEntity) -> None:
        for obj in objs:
            self._dh("delete_{type}")(obj.key, **self.DELETE_KWARGS)
        wait_deleted(*objs)

    def cleanup(self) -> None:
        """Delete what a failed test left in the project."""
        self._delete(
            *self._dh("list_{type}s")(self.project.name, **self.LIST_ALL_KWARGS)
        )

    def test_create_delete(self):
        """Create and delete by key, by name and id, and through the project."""
        for d in self.DICTS:
            obj = self._new(d)
            self._dh("delete_{type}")(obj.key, **self.DELETE_KWARGS)
            wait_deleted(obj)

            obj = self._new(d)
            self._dh("delete_{type}")(
                obj.name,
                project=self.project.name,
                entity_id=obj.id,
                **self.DELETE_KWARGS,
            )
            wait_deleted(obj)

            obj = self._project("new_{type}")(**d)
            assert isinstance(obj, self.ENTITY_CLASS)
            self._project("delete_{type}")(obj.key, **self.DELETE_KWARGS)
            wait_deleted(obj)

        assert self._list() == []

    def test_list(self):
        """List from dh and from the project."""
        assert self._list() == []
        created = sorted(self._new(d).id for d in self.DICTS)

        listed = self._list()
        assert all(isinstance(obj, self.ENTITY_CLASS) for obj in listed)
        assert sorted(obj.id for obj in listed) == created
        assert sorted(obj.id for obj in self._project("list_{type}s")()) == created

        self._delete(*listed)
        assert self._list() == []

    def test_get(self):
        """Get by key, by name, by name and id, and through the project."""
        created = []
        for d in self.DICTS:
            obj = self._new(d)
            created.append(obj)
            for got in (
                self._dh("get_{type}")(obj.key),
                self._dh("get_{type}")(obj.name, project=self.project.name),
                self._dh("get_{type}")(
                    obj.name, project=self.project.name, entity_id=obj.id
                ),
                self._project("get_{type}")(obj.key),
            ):
                assert isinstance(got, self.ENTITY_CLASS)
                assert got.id == obj.id

        self._delete(*created)

    def test_update_refresh(self):
        """Update from the entity, dh and the project; refresh after an update elsewhere."""
        obj = self._new(self.DICTS[0])

        obj.metadata.description = "updated by the entity"
        obj.update()
        stored = self._dh("get_{type}")(obj.key)
        assert stored.metadata.description == "updated by the entity"

        obj.metadata.description = "updated by dh"
        updated = self._dh("update_{type}")(obj)
        assert updated.metadata.description == "updated by dh"

        obj.metadata.description = "updated by the project"
        updated = self._project("update_{type}")(obj)
        assert updated.metadata.description == "updated by the project"

        stored = self._dh("get_{type}")(obj.key)
        stored.metadata.description = "updated elsewhere"
        stored.update()
        obj.refresh()
        assert obj.metadata.description == "updated elsewhere"

        self._delete(obj)

    def test_import_load(self):
        """Import an exported entity, then load it over the stored one and after its deletion."""
        obj = self._new(self.DICTS[0], description="exported")
        file = Path(obj.export())
        assert file.exists()
        self._delete(obj)

        imported = self._dh("import_{type}")(file=str(file))
        assert isinstance(imported, self.ENTITY_CLASS)
        assert imported.name == obj.name
        assert imported.kind == obj.kind
        assert imported.metadata.description == "exported"

        imported.metadata.description = "changed"
        imported.update()
        loaded = self._dh("load_{type}")(str(file))
        assert isinstance(loaded, self.ENTITY_CLASS)
        assert loaded.id == imported.id
        stored = self._dh("get_{type}")(loaded.key)
        assert stored.metadata.description == "exported"

        self._delete(loaded)
        loaded = self._dh("load_{type}")(str(file))
        assert loaded.id == imported.id
        stored = self._dh("get_{type}")(loaded.key)
        assert stored.metadata.description == "exported"

        self._delete(loaded)
        file.unlink()


class VersionedEntityCRUD(EntityCRUD):
    """Tests of an entity type with versions."""

    LIST_ALL_KWARGS: ClassVar[dict] = {"versions": "all"}

    def test_versions(self):
        """Get the versions of a name from dh and the project, and delete them all."""
        d = {k: v for k, v in self.DICTS[0].items() if k != "uuid"}
        created = sorted(self._new(d).id for _ in range(3))

        versions = self._dh("get_{type}_versions")(d["name"], project=self.project.name)
        assert all(isinstance(v, self.ENTITY_CLASS) for v in versions)
        assert sorted(v.id for v in versions) == created
        project_versions = self._project("get_{type}_versions")(d["name"])
        assert sorted(v.id for v in project_versions) == created

        self._dh("delete_{type}")(
            d["name"],
            project=self.project.name,
            delete_all_versions=True,
            **self.DELETE_KWARGS,
        )
        wait_deleted(*versions)
        assert self._list() == []


class TestArtifactCRUD(VersionedEntityCRUD):
    ENTITY_TYPE = "artifact"
    ENTITY_CLASS = Artifact
    DELETE_KWARGS: ClassVar[dict] = {"cascade": False}
    DICTS: ClassVar[list[dict]] = [
        {
            "name": "test1",
            "uuid": "d150bcca-bb64-451d-8455-dff862254b95",
            "path": "./data/test.csv",
            "kind": "artifact",
        },
        {
            "name": "test2",
            "uuid": "31acdd2d-0c41-428c-b68b-1b133da9e97b",
            "path": "s3://bucket/key.csv",
            "kind": "artifact",
        },
        {
            "name": "test4",
            "uuid": "2618d9c4-cd61-440f-aebb-7e5761709f3b",
            "path": "https://url.com/file.csv",
            "kind": "artifact",
        },
    ]


class TestDataitemCRUD(VersionedEntityCRUD):
    ENTITY_TYPE = "dataitem"
    ENTITY_CLASS = Dataitem
    DELETE_KWARGS: ClassVar[dict] = {"cascade": False}
    DICTS: ClassVar[list[dict]] = [
        {
            "name": "test1",
            "uuid": "d150bcca-bb64-451d-8455-dff862254b95",
            "path": "./data/test.csv",
            "kind": "dataitem",
        },
        {
            "name": "test2",
            "uuid": "31acdd2d-0c41-428c-b68b-1b133da9e97b",
            "path": "s3://bucket/key.csv",
            "kind": "dataitem",
        },
        {
            "name": "test3",
            "uuid": "b4a3dfdc-b917-44c4-9a29-613dcf734244",
            "path": "sql://database/schema/table",
            "kind": "dataitem",
        },
        {
            "name": "test4",
            "uuid": "2618d9c4-cd61-440f-aebb-7e5761709f3b",
            "path": "https://url.com/file.csv",
            "kind": "dataitem",
        },
    ]


class TestModelCRUD(VersionedEntityCRUD):
    ENTITY_TYPE = "model"
    ENTITY_CLASS = Model
    DELETE_KWARGS: ClassVar[dict] = {"cascade": False}
    DICTS: ClassVar[list[dict]] = [
        {
            "name": "test1",
            "uuid": "d150bcca-bb64-451d-8455-dff862254b95",
            "path": "./data/my_random_forest_model.pkl",
            "kind": "model",
        },
        {
            "name": "test2",
            "uuid": "31acdd2d-0c41-428c-b68b-1b133da9e97b",
            "path": "s3://bucket/model.pkl",
            "kind": "model",
        },
    ]


class TestContainerimageCRUD(VersionedEntityCRUD):
    ENTITY_TYPE = "containerimage"
    ENTITY_CLASS = Containerimage
    DELETE_KWARGS: ClassVar[dict] = {"cascade": False}
    DICTS: ClassVar[list[dict]] = [
        {
            "name": "test1",
            "kind": "container-image",
            "image": "hello-world:latest",
        },
        {
            "name": "test2",
            "kind": "container-image",
            "image": "python:3.12-slim",
        },
    ]


class TestFunctionCRUD(VersionedEntityCRUD):
    ENTITY_TYPE = "function"
    ENTITY_CLASS = Function
    DICTS: ClassVar[list[dict]] = [
        {
            "name": "test1",
            "uuid": "d150bcca-bb64-451d-8455-dff862254b95",
            "kind": "python",
            "code": "def main(): return 'Hello, World!'",
            "python_version": "PYTHON3_12",
            "handler": "main",
        },
        {
            "name": "test2",
            "uuid": "31acdd2d-0c41-428c-b68b-1b133da9e97b",
            "kind": "python",
            "code": "def main(): return 'Hello, World!'",
            "python_version": "PYTHON3_12",
            "handler": "main",
        },
        {
            "name": "test3",
            "uuid": "b4a3dfdc-b917-44c4-9a29-613dcf734244",
            "kind": "container",
            "image": "hello-world:latest",
        },
    ]


class TestWorkflowCRUD(VersionedEntityCRUD):
    ENTITY_TYPE = "workflow"
    ENTITY_CLASS = Workflow
    DICTS: ClassVar[list[dict]] = [
        {
            "name": "test1",
            "uuid": "d150bcca-bb64-451d-8455-dff862254b95",
            "kind": "hera",
            "code": "def pipeline(): pass",
            "handler": "pipeline",
        },
        {
            "name": "test2",
            "uuid": "31acdd2d-0c41-428c-b68b-1b133da9e97b",
            "kind": "hera",
            "code": "def pipeline(): pass",
            "handler": "pipeline",
        },
    ]


class TestSecretCRUD(EntityCRUD):
    ENTITY_TYPE = "secret"
    ENTITY_CLASS = Secret
    DICTS: ClassVar[list[dict]] = [
        {"name": "test-secret-1", "secret_value": "value-1"},
        {"name": "test-secret-2", "secret_value": "value-2"},
        {"name": "test-secret-3", "secret_value": "value-3"},
    ]

    def test_secret_value(self):
        """Read the value given at creation, set a new one and read it."""
        secret = self._new(self.DICTS[0])
        assert secret.read_secret_value() == self.DICTS[0]["secret_value"]

        secret.set_secret_value("updated-value")
        assert secret.read_secret_value() == "updated-value"

        self._delete(secret)
