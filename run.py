"""
Run the test scenarios, by group or by folder.

A scenario is a folder sN-name with a main.py and a groups file that lists its groups, one
per line. Without targets every scenario runs except the gpu ones. The crud scenarios run
first, one at a time, because they delete and recreate the shared project; the others run in
parallel, or one at a time with --sequential. Each scenario runs from its own folder, and
every line it prints starts with its name. At the end a summary lists each scenario with its
result and duration, and the last line printed by each failed one.

In a terminal or in Jupyter the results are green or red, and so are the ERROR lines of the
scenarios; FORCE_COLOR=1 forces colors elsewhere and NO_COLOR=1 turns them off.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FIRST_GROUP = "crud"
EXCLUDED_BY_DEFAULT = {"gpu"}
DEFAULT_PROJECT = "digitalhub-tests"
SCENARIO_NAME = re.compile(r"s(\d+)-")
ERROR_LINE = re.compile(r"\S+ \S+ (ERROR|CRITICAL) ")
GREEN, RED, RESET = "\x1b[32m", "\x1b[31m", "\x1b[0m"


def discover(root: Path) -> dict[str, list[str]]:
    """Map each scenario folder to its groups, in numeric order."""
    folders = sorted(
        (
            path
            for path in root.iterdir()
            if SCENARIO_NAME.match(path.name) and (path / "main.py").is_file()
        ),
        key=lambda path: int(SCENARIO_NAME.match(path.name).group(1)),
    )
    missing = [path.name for path in folders if not (path / "groups").is_file()]
    if missing:
        raise ValueError(f"No groups file in: {', '.join(missing)}")
    return {path.name: (path / "groups").read_text().split() for path in folders}


def select(scenarios: dict[str, list[str]], targets: list[str]) -> list[str]:
    """Scenarios named by the targets, groups or folders, or all but the excluded groups."""
    if not targets:
        return [
            name
            for name, groups in scenarios.items()
            if not EXCLUDED_BY_DEFAULT & set(groups)
        ]
    groups = {group for names in scenarios.values() for group in names}
    unknown = [
        target for target in targets if target not in scenarios and target not in groups
    ]
    if unknown:
        raise ValueError(
            f"Unknown targets: {', '.join(unknown)}. Groups: {', '.join(sorted(groups))}. "
            f"Folders: {', '.join(scenarios)}."
        )
    return [
        name
        for name, names in scenarios.items()
        if name in targets or set(names) & set(targets)
    ]


def colors_wanted(env: Mapping[str, str], is_tty: bool) -> bool:
    """Colors in a terminal or in Jupyter, unless NO_COLOR; FORCE_COLOR forces them."""
    if env.get("NO_COLOR"):
        return False
    return bool(env.get("FORCE_COLOR")) or is_tty or "JPY_PARENT_PID" in env


@dataclass
class Result:
    passed: bool
    seconds: float
    last_line: str


def duration(seconds: float) -> str:
    minutes, rest = divmod(round(seconds), 60)
    return f"{minutes}m{rest:02d}s"


class Output:
    """Prints whole lines from several threads, in color when wanted."""

    def __init__(self, colors: bool) -> None:
        self.colors = colors
        self.lock = threading.Lock()

    def print(self, text: str, color: str = "") -> None:
        with self.lock:
            print(
                f"{color}{text}{RESET}" if color and self.colors else text, flush=True
            )


def run_scenario(name: str, running: list[subprocess.Popen], output: Output) -> Result:
    """Run one scenario and print its output with its name in front."""
    start = time.monotonic()
    output.print(f"[{name}] START {time.strftime('%H:%M:%S')}")
    proc = subprocess.Popen(
        [sys.executable, "main.py"],
        cwd=ROOT / name,
        env={**os.environ, "PYTHONUNBUFFERED": "1"},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    running.append(proc)
    last_line = ""
    for line in proc.stdout:
        output.print(f"[{name}] {line.rstrip()}", RED if ERROR_LINE.match(line) else "")
        last_line = line.strip() or last_line
    result = Result(proc.wait() == 0, time.monotonic() - start, last_line)
    output.print(
        f"[{name}] {'OK' if result.passed else 'FAILED'} {time.strftime('%H:%M:%S')} "
        f"({duration(result.seconds)})",
        GREEN if result.passed else RED,
    )
    return result


def print_summary(
    output: Output,
    scenarios: dict[str, list[str]],
    results: dict[str, Result],
    seconds: float,
) -> None:
    """One row per scenario with groups, result and duration, and why each failed one failed."""
    project = os.environ["PROJECT_NAME_TEST"]
    output.print(
        f"== Summary: project {project}, {len(results)} scenarios in {duration(seconds)} =="
    )
    name_width = max(len(name) for name in results)
    groups_width = max(len(",".join(scenarios[name])) for name in results)
    for name, result in results.items():
        output.print(
            f"{name:<{name_width}}  {','.join(scenarios[name]):<{groups_width}}  "
            f"{'OK' if result.passed else 'FAILED':<6}  {duration(result.seconds)}",
            GREEN if result.passed else RED,
        )
        if not result.passed and result.last_line:
            output.print(f"{'':<{name_width}}  {result.last_line}")
    failed = [name for name, result in results.items() if not result.passed]
    totals = f"{len(results) - len(failed)} OK, {len(failed)} FAILED"
    if failed:
        output.print(f"== {totals}: {', '.join(failed)} ==", RED)
    else:
        output.print(f"== {totals} ==", GREEN)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("targets", nargs="*", help="groups or scenario folders")
    parser.add_argument(
        "--project",
        help=f"project name, else PROJECT_NAME_TEST, else {DEFAULT_PROJECT}",
    )
    parser.add_argument(
        "--sequential", action="store_true", help="run one scenario at a time"
    )
    args = parser.parse_args(argv)

    try:
        scenarios = discover(ROOT)
        selected = select(scenarios, args.targets)
    except ValueError as error:
        parser.error(str(error))
    os.environ["PROJECT_NAME_TEST"] = args.project or os.environ.get(
        "PROJECT_NAME_TEST", DEFAULT_PROJECT
    )
    first = [name for name in selected if FIRST_GROUP in scenarios[name]]
    rest = [name for name in selected if name not in first]

    results: dict[str, Result] = {}
    start = time.monotonic()
    running: list[subprocess.Popen] = []
    output = Output(colors_wanted(os.environ, sys.stdout.isatty()))
    try:
        for name in first + (rest if args.sequential else []):
            results[name] = run_scenario(name, running, output)
        if not args.sequential:
            threads = [
                threading.Thread(
                    target=lambda name=name: results.__setitem__(
                        name, run_scenario(name, running, output)
                    ),
                    daemon=True,
                )
                for name in rest
            ]
            for thread in threads:
                thread.start()
            while any(thread.is_alive() for thread in threads):
                time.sleep(0.5)
    except KeyboardInterrupt:
        for proc in running:
            proc.terminate()
        for proc in running:
            proc.wait()
        print("Interrupted", flush=True)
        return 130

    ordered = {name: results[name] for name in selected}
    print_summary(output, scenarios, ordered, time.monotonic() - start)
    return 0 if all(result.passed for result in ordered.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
