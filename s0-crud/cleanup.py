from __future__ import annotations

import typing

import digitalhub as dh

from checks import wait_deleted

if typing.TYPE_CHECKING:
    from digitalhub.entities.project._base.entity import Project


def delete_executables(project: Project) -> None:
    """Delete the triggers, runs, tasks and functions of the project, each group after the one before."""
    triggers = dh.list_triggers(project.name)
    for trigger in triggers:
        dh.delete_trigger(trigger.key)
    wait_deleted(*triggers)

    runs = dh.list_runs(project.name)
    for run in runs:
        dh.delete_run(run.key)
    wait_deleted(*runs)

    tasks = dh.list_tasks(project.name)
    for task in tasks:
        dh.delete_task(task.key)
    wait_deleted(*tasks)

    functions = dh.list_functions(project.name, versions="all")
    for function in functions:
        dh.delete_function(function.key)
    wait_deleted(*functions)
