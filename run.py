"""
Run the test scenarios, by group or by folder.

A scenario is a folder sN-name with a main.py and a groups file that lists its groups, one
per line. Without targets every scenario runs except the gpu ones. The crud scenarios run
first, one at a time, because they delete and recreate the shared project; the others run in
parallel, or one at a time with --sequential. Each scenario runs from its own folder, and
every line it prints starts with its name.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FIRST_GROUP = "crud"
EXCLUDED_BY_DEFAULT = {"gpu"}
DEFAULT_PROJECT = "digitalhub-tests"
SCENARIO_NAME = re.compile(r"s(\d+)-")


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


def log(lock: threading.Lock, name: str, message: str) -> None:
    with lock:
        print(f"[{name}] {message}", flush=True)


def run_scenario(
    name: str, running: list[subprocess.Popen], lock: threading.Lock
) -> bool:
    """Run one scenario, print its output with its name in front, and tell whether it passed."""
    start = time.monotonic()
    log(lock, name, f"START {time.strftime('%H:%M:%S')}")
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
    for line in proc.stdout:
        log(lock, name, line.rstrip("\n"))
    passed = proc.wait() == 0
    minutes, seconds = divmod(round(time.monotonic() - start), 60)
    log(
        lock,
        name,
        f"{'OK' if passed else 'FAILED'} {time.strftime('%H:%M:%S')} ({minutes}m{seconds:02d}s)",
    )
    return passed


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

    results: dict[str, bool] = {}
    running: list[subprocess.Popen] = []
    lock = threading.Lock()
    try:
        for name in first + (rest if args.sequential else []):
            results[name] = run_scenario(name, running, lock)
        if not args.sequential:
            threads = [
                threading.Thread(
                    target=lambda name=name: results.__setitem__(
                        name, run_scenario(name, running, lock)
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

    failed = [name for name in selected if not results.get(name)]
    summary = f"{len(selected) - len(failed)} OK, {len(failed)} FAILED"
    print(
        f"== {summary}: {', '.join(failed)} ==" if failed else f"== {summary} ==",
        flush=True,
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
