# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0
"""
Unit tests for the entity Trigger
"""

from __future__ import annotations

import typing
from pathlib import Path

import digitalhub as dh
from cleanup import delete_executables
from digitalhub.entities.trigger._base.entity import Trigger

from checks import wait_deleted

if typing.TYPE_CHECKING:
    from digitalhub.entities.function._base.entity import Function
    from digitalhub.entities.project._base.entity import Project
    from digitalhub.entities.task._base.entity import Task


TRIGGER_DICTS = [
    {
        "name": "test1",
        "kind": "scheduler",
        "schedule": "0 0 * * * ?",
    },
    {
        "name": "test2",
        "kind": "scheduler",
        "schedule": "0 12 * * * ?",
    },
    {
        "name": "test3",
        "kind": "lifecycle",
        "key": "store://test/artifacts/*",
        "states": ["READY"],
    },
]


class TestTriggerCRUD:
    def __init__(self, project: Project):
        self.project = project

    def cleanup(self) -> None:
        delete_executables(self.project)

    def _new_function(self) -> tuple[Function, Task]:
        function = dh.new_function(
            project=self.project.name,
            name="trigger-function",
            kind="python",
            code="def handler(): return 'test'",
            handler="handler",
            python_version="PYTHON3_12",
        )
        return function, function.new_task(action="job")

    def _new(self, function: Function, task: Task, d: dict, **kwargs) -> Trigger:
        trigger = dh.new_trigger(
            project=self.project.name,
            task=task._get_task_string(),
            function=function._get_executable_string(),
            **d,
            **kwargs,
        )
        assert isinstance(trigger, Trigger)
        assert trigger.name == d["name"]
        assert trigger.kind == d["kind"]
        return trigger

    def _delete(self, *triggers: Trigger) -> None:
        for trigger in triggers:
            dh.delete_trigger(trigger.key)
        wait_deleted(*triggers)

    def test_create_delete(self):
        """Create from dh, with task and function given by key, and from the function; delete by key and by name and id."""
        function, task = self._new_function()

        for d in TRIGGER_DICTS:
            trigger = self._new(function, task, d)
            dh.delete_trigger(trigger.key)
            wait_deleted(trigger)

            trigger = dh.new_trigger(
                project=self.project.name, task=task.key, function=function.key, **d
            )
            dh.delete_trigger(
                trigger.name, project=self.project.name, entity_id=trigger.id
            )
            wait_deleted(trigger)

            trigger = function.trigger(action="job", **d)
            assert isinstance(trigger, Trigger)
            self._delete(trigger)

        assert dh.list_triggers(self.project.name) == []

    def test_list(self):
        """List from dh and from the function."""
        function, task = self._new_function()
        assert dh.list_triggers(self.project.name) == []
        created = sorted(self._new(function, task, d).id for d in TRIGGER_DICTS)

        listed = dh.list_triggers(self.project.name)
        assert all(isinstance(trigger, Trigger) for trigger in listed)
        assert sorted(trigger.id for trigger in listed) == created
        assert sorted(trigger.id for trigger in function.list_triggers()) == created

        self._delete(*listed)
        assert dh.list_triggers(self.project.name) == []

    def test_get(self):
        """Get by name and id, by key and through the function."""
        function, task = self._new_function()

        triggers = []
        for d in TRIGGER_DICTS:
            trigger = self._new(function, task, d)
            triggers.append(trigger)
            for got in (
                dh.get_trigger(
                    trigger.name, project=self.project.name, entity_id=trigger.id
                ),
                dh.get_trigger(trigger.key),
                function.get_trigger(trigger.key),
            ):
                assert isinstance(got, Trigger)
                assert got.id == trigger.id

        self._delete(*triggers)

    def test_update_refresh(self):
        """Update from the entity; refresh after an update elsewhere."""
        function, task = self._new_function()
        trigger = self._new(function, task, TRIGGER_DICTS[0])

        trigger.metadata.description = "updated by the entity"
        trigger.update()
        stored = dh.get_trigger(trigger.key)
        assert stored.metadata.description == "updated by the entity"

        stored.metadata.description = "updated elsewhere"
        stored.update()
        trigger.refresh()
        assert trigger.metadata.description == "updated elsewhere"

        self._delete(trigger)

    def test_import_load(self):
        """Import an exported trigger, then load it over the stored one and after its deletion."""
        function, task = self._new_function()
        trigger = self._new(function, task, TRIGGER_DICTS[0], description="exported")
        file = Path(trigger.export())
        assert file.exists()
        self._delete(trigger)

        imported = dh.import_trigger(file=str(file))
        assert isinstance(imported, Trigger)
        assert imported.name == trigger.name
        assert imported.kind == trigger.kind
        assert imported.metadata.description == "exported"

        imported.metadata.description = "changed"
        imported.update()
        loaded = dh.load_trigger(str(file))
        assert isinstance(loaded, Trigger)
        assert loaded.id == imported.id
        assert dh.get_trigger(loaded.key).metadata.description == "exported"

        self._delete(loaded)
        loaded = dh.load_trigger(str(file))
        assert loaded.id == imported.id

        self._delete(loaded)
        file.unlink()
