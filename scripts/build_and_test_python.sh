#!/usr/bin/env bash

# Runs the Python checks and tests the python-tests GitHub Action runs.
# mise.toml pins Python and pandoc; the Python packages go in the .venv that mise creates.

# Force execution to halt if there are any errors in this script:
set -e
set -o pipefail

if ! command -v mise > /dev/null ; then
  echo "mise is not installed"
  exit 0
fi

# Run from the project root, wherever this script is called from
cd "$(dirname "$0")/.."

run() { mise exec -- "$@"; }

mise install python uv pandoc
run uv pip install --quiet -r build/requirements.txt -r doc/requirements.txt flake8 pytest
run python --version
run pandoc --version | head -1

echo "--- Check type hints"
(cd build && run ./check_type_hints.sh)

echo "--- Lint with flake8"
run ./scripts/lint_python_with_flake8.sh

echo "--- Test build/ with pytest"
(cd build && run python -m pytest --junitxml=test-reports/report.xml)

echo "--- Test doc/sphinx"
(cd doc/sphinx/tests && run python -m unittest discover -t ../.. --verbose)
