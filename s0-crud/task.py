# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0
"""
Unit tests for the entity Task
"""

from __future__ import annotations

import typing
from pathlib import Path

import digitalhub as dh
from cleanup import delete_executables
from digitalhub.entities.task._base.entity import Task

from checks import wait_deleted

if typing.TYPE_CHECKING:
    from digitalhub.entities.function._base.entity import Function
    from digitalhub.entities.project._base.entity import Project

ACTIONS = ("job", "serve")


class TestTaskCRUD:
    def __init__(self, project: Project):
        self.project = project

    def cleanup(self) -> None:
        delete_executables(self.project)

    def _new_function(self) -> Function:
        return dh.new_function(
            project=self.project.name,
            name="task-function",
            kind="container",
            image="hello-world:latest",
        )

    def test_create_delete(self):
        """Create from the function for each action; delete by key and through the function."""
        function = self._new_function()

        for action in ACTIONS:
            task = function.new_task(action=action)
            assert isinstance(task, Task)
            assert task.kind == f"container+{action}"
            assert task.spec.function == function._get_executable_string()
            dh.delete_task(task.key)
            wait_deleted(task)

            task = function.new_task(action=action)
            function.delete_task(action=action)
            wait_deleted(task)

        assert dh.list_tasks(self.project.name) == []

    def test_list(self):
        """List from dh, the project and the function."""
        function = self._new_function()
        assert dh.list_tasks(self.project.name) == []
        created = sorted(function.new_task(action=action).id for action in ACTIONS)

        listed = dh.list_tasks(self.project.name)
        assert all(isinstance(task, Task) for task in listed)
        assert sorted(task.id for task in listed) == created
        assert sorted(task.id for task in self.project.list_tasks()) == created
        assert sorted(task.id for task in function.list_tasks()) == created

        for task in listed:
            dh.delete_task(task.key)
        wait_deleted(*listed)
        assert dh.list_tasks(self.project.name) == []

    def test_get(self):
        """Get by name, by key and through the function."""
        function = self._new_function()

        tasks = []
        for action in ACTIONS:
            task = function.new_task(action=action)
            tasks.append(task)
            for got in (
                dh.get_task(task.name, project=self.project.name),
                dh.get_task(task.key),
                function.get_task(action),
            ):
                assert isinstance(got, Task)
                assert got.id == task.id

        for task in tasks:
            dh.delete_task(task.key)
        wait_deleted(*tasks)

    def test_import_load(self):
        """Import an exported task, then load it over the stored one and after its deletion."""
        task = self._new_function().new_task(action="job")
        file = Path(task.export())
        assert file.exists()
        dh.delete_task(task.key)
        wait_deleted(task)

        imported = dh.import_task(file=str(file))
        assert isinstance(imported, Task)
        assert imported.kind == task.kind

        loaded = dh.load_task(str(file))
        assert isinstance(loaded, Task)
        assert loaded.id == imported.id

        dh.delete_task(loaded.key)
        wait_deleted(loaded)
        loaded = dh.load_task(str(file))
        assert loaded.id == imported.id

        dh.delete_task(loaded.key)
        wait_deleted(loaded)
        file.unlink()
