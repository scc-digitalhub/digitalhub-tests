# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0
"""
Unit tests for the entity Run
"""

from __future__ import annotations

import typing
from pathlib import Path

import digitalhub as dh
from cleanup import delete_executables
from digitalhub.entities.run._base.entity import Run

from checks import wait_deleted

if typing.TYPE_CHECKING:
    from digitalhub.entities.project._base.entity import Project
    from digitalhub.entities.task._base.entity import Task

JOB_RUN_KIND = "python+job:run"


class TestRunCRUD:
    def __init__(self, project: Project):
        self.project = project

    def cleanup(self) -> None:
        delete_executables(self.project)

    def _new_task(self, action: str = "job") -> Task:
        function = dh.new_function(
            project=self.project.name,
            name="run-function",
            kind="python",
            code="def handler(x=1): return x * 2",
            handler="handler",
            python_version="PYTHON3_12",
        )
        return function.new_task(action=action)

    def _delete(self, *runs: Run) -> None:
        for run in runs:
            dh.delete_run(run.key)
        wait_deleted(*runs)

    def test_create_delete(self):
        """Create runs of a job and a build task; delete by key and by id."""
        for action in ("job", "build"):
            task = self._new_task(action)
            run_kind = f"python+{action}:run"

            run = task.run(run_kind=run_kind)
            assert isinstance(run, Run)
            assert run.kind == run_kind
            dh.delete_run(run.key)
            wait_deleted(run)

            run = task.run(run_kind=run_kind)
            dh.delete_run(run.id, project=self.project.name, entity_id=run.id)
            wait_deleted(run)

        assert dh.list_runs(self.project.name) == []

    def test_list(self):
        """List from dh and from the project."""
        task = self._new_task()
        assert dh.list_runs(self.project.name) == []
        created = sorted(task.run(run_kind=JOB_RUN_KIND).id for _ in range(3))

        listed = dh.list_runs(self.project.name)
        assert all(isinstance(run, Run) for run in listed)
        assert sorted(run.id for run in listed) == created
        assert sorted(run.id for run in self.project.list_runs()) == created

        self._delete(*listed)
        assert dh.list_runs(self.project.name) == []

    def test_get(self):
        """Get by key from dh and from the project."""
        task = self._new_task()
        runs = [task.run(run_kind=JOB_RUN_KIND) for _ in range(2)]
        for run in runs:
            for got in (dh.get_run(run.key), self.project.get_run(run.key)):
                assert isinstance(got, Run)
                assert got.id == run.id

        self._delete(*runs)

    def test_update_refresh(self):
        """Update from dh and the project; refresh after an update elsewhere."""
        run = self._new_task().run(run_kind=JOB_RUN_KIND)

        run.metadata.description = "updated by dh"
        assert dh.update_run(run).metadata.description == "updated by dh"

        run.metadata.description = "updated by the project"
        updated = self.project.update_run(run)
        assert updated.metadata.description == "updated by the project"

        stored = dh.get_run(run.key)
        stored.metadata.description = "updated elsewhere"
        stored.update()
        run.refresh()
        assert run.metadata.description == "updated elsewhere"

        self._delete(run)

    def test_import_load(self):
        """Import an exported run, then load it over the stored one and after its deletion."""
        run = self._new_task().run(run_kind=JOB_RUN_KIND)
        file = Path(run.export())
        assert file.exists()
        self._delete(run)

        imported = dh.import_run(file=str(file))
        assert isinstance(imported, Run)
        assert imported.kind == JOB_RUN_KIND

        loaded = dh.load_run(str(file))
        assert isinstance(loaded, Run)
        assert loaded.id == imported.id

        self._delete(loaded)
        loaded = dh.load_run(str(file))
        assert loaded.id == imported.id

        self._delete(loaded)
        file.unlink()

    def test_extensions(self):
        """Add an autoscaler extension to a run, find it on the stored run and delete it."""
        run = self._new_task().run(run_kind=JOB_RUN_KIND)

        extension = run.add_extension("autoscaler", auto_stop=3600)
        assert extension.kind == "autoscaler"
        run.refresh()
        assert [e.id for e in run.extensions] == [extension.id]

        run.delete_extension(extension.id)
        run.refresh()
        assert run.extensions == []

        self._delete(run)
