# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0
"""
Unit tests for the entity Project
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import digitalhub as dh
from digitalhub.entities.project._base.entity import Project

from checks import wait_deleted

PROJECT_NAME_TEST = os.environ.get("PROJECT_NAME_TEST", "digitalhub-tests")
PROJECT_DICTS = [
    {
        "name": f"{PROJECT_NAME_TEST}-1",
        "description": "Test project 1",
        "labels": ["test", "project1"],
    },
    {
        "name": f"{PROJECT_NAME_TEST}-2",
        "description": "Test project 2",
        "labels": ["test", "project2"],
    },
    {
        "name": f"{PROJECT_NAME_TEST}-3",
        "description": "Test project 3",
    },
]

EMBEDDED_ENTITIES = {
    "functions": {
        "name": "test-function",
        "kind": "python",
        "code": "def main(): return 'test'",
        "handler": "main",
        "python_version": "PYTHON3_10",
        "embedded": True,
    },
    "artifacts": {
        "name": "test-artifact",
        "kind": "artifact",
        "path": "./test.csv",
        "embedded": True,
    },
    "models": {
        "name": "test-model",
        "kind": "mlflow",
        "path": "./model",
        "embedded": True,
    },
    "dataitems": {
        "name": "test-dataitem",
        "kind": "table",
        "path": "./test.csv",
        "embedded": True,
    },
}

SEARCH_TIMEOUT = 120
SEARCH_INTERVAL = 2


class TestProjectCRUD:
    def __init__(self, project: Project):
        self.project = project

    def _delete(self, *projects: Project) -> None:
        for p in projects:
            dh.delete_project(p.name)
        wait_deleted(*projects)

    def cleanup(self) -> None:
        """Delete the test projects that a failed test left behind."""
        names = {d["name"] for d in PROJECT_DICTS}
        self._delete(*(p for p in dh.list_projects() if p.name in names))

    def test_create_delete(self):
        """Create with new and get_or_create, and delete."""
        for d in PROJECT_DICTS:
            p = dh.new_project(**d)
            assert isinstance(p, Project)
            assert p.name == d["name"]
            self._delete(p)

            p = dh.get_or_create_project(**d)
            assert isinstance(p, Project)
            assert p.name == d["name"]
            assert dh.get_or_create_project(**d).id == p.id
            self._delete(p)

    def test_get_list(self):
        """Get each project and find it in the list."""
        projects = [dh.new_project(**d) for d in PROJECT_DICTS]

        for proj in projects:
            p = dh.get_project(proj.name)
            assert isinstance(p, Project)
            assert p.name == proj.name

        listed = {p.name for p in dh.list_projects()}
        assert {p.name for p in projects} <= listed

        self._delete(*projects)

    def test_update_refresh(self):
        """Update from dh and from the entity; refresh after an update elsewhere."""
        p = dh.new_project(**PROJECT_DICTS[0])

        p.metadata.description = "Updated description"
        p = dh.update_project(p)
        assert p.metadata.description == "Updated description"
        assert dh.get_project(p.name).metadata.description == "Updated description"

        p.metadata.description = "Another update"
        p.update()
        assert p.metadata.description == "Another update"

        p2 = dh.get_project(p.name)
        p2.metadata.description = "Yet another update"
        p2.update()
        p.refresh()
        assert p.metadata.description == "Yet another update"

        self._delete(p)

    def test_export_import(self):
        """Export a project with embedded entities, delete it and import it back."""
        p = dh.new_project(**PROJECT_DICTS[0])
        p.new_function(**EMBEDDED_ENTITIES["functions"])
        p.new_artifact(**EMBEDDED_ENTITIES["artifacts"])
        p.new_model(**EMBEDDED_ENTITIES["models"])
        p.new_dataitem(**EMBEDDED_ENTITIES["dataitems"])

        export_path = p.export()
        assert Path(export_path).exists()
        self._delete(p)

        p2 = dh.import_project(export_path, reset_id=False)
        assert isinstance(p2, Project)
        assert p2.name == p.name
        assert [f.name for f in p2.list_functions()] == ["test-function"]
        assert [a.name for a in p2.list_artifacts()] == ["test-artifact"]
        assert [m.name for m in p2.list_models()] == ["test-model"]
        assert [d.name for d in p2.list_dataitems()] == ["test-dataitem"]

        self._delete(p2)
        Path(export_path).unlink(missing_ok=True)

    def test_load(self):
        """Load an exported project over the stored one and after its deletion."""
        d = PROJECT_DICTS[1]
        p = dh.new_project(**d)
        export_path = p.export()

        p.metadata.description = "changed"
        p.update()
        loaded = dh.load_project(export_path)
        assert isinstance(loaded, Project)
        assert loaded.name == p.name
        assert dh.get_project(p.name).metadata.description == d["description"]

        self._delete(p)
        loaded = dh.load_project(export_path)
        assert dh.get_project(loaded.name).metadata.description == d["description"]

        self._delete(loaded)
        Path(export_path).unlink(missing_ok=True)

    def test_search(self):
        """Find an artifact of the shared project with the search of Core."""
        art = self.project.new_artifact(
            name="test-search",
            kind="artifact",
            path="s3://bucket/search.csv",
            description="searched by the CRUD tests",
        )

        deadline = time.monotonic() + SEARCH_TIMEOUT
        while True:
            found, _ = dh.search_entity(
                self.project.name, entity_types=["artifact"], name=art.name
            )
            if art.id in [e.id for e in found] or time.monotonic() > deadline:
                break
            time.sleep(SEARCH_INTERVAL)
        assert art.id in [e.id for e in found]

        found, _ = self.project.search_entity(
            entity_types=["artifact"], description="searched by the CRUD tests"
        )
        assert art.id in [e.id for e in found]

        dh.delete_artifact(art.key, cascade=False)
        wait_deleted(art)
