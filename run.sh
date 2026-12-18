#!/bin/bash
# Run test scenarios in parallel, by group or folder; without targets all but the gpu group.
# Usage: ./run.sh PROJECT_NAME_TEST [groups or folders...]

if [ "$#" -lt 1 ]; then
    echo "Usage: $0 PROJECT_NAME_TEST [groups or folders...]" >&2
    exit 1
fi

cd "$(dirname "$0")"
exec python run.py --project "$1" "${@:2}"
