#!/bin/bash
# Docker entrypoint: run test scenarios one at a time, by group or folder; without targets all
# but the gpu group. The project comes from PROJECT_NAME_TEST, else digitalhub-tests.
# Usage: ./execute.sh [groups or folders...]

cd "$(dirname "$0")"
exec python run.py --sequential "$@"
