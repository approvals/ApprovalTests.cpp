#!/usr/bin/env sh
set -e

# Lint only the Python files in git, so local build folders (cmake-build-*, out, venvs) are skipped
cd "$(dirname "$0")/.."
FILES=$(git ls-files '*.py')

# stop the build if there are Python syntax errors or undefined names
flake8 $FILES --count --select=E9,F63,F7,F82 --show-source --statistics
# exit-zero treats all errors as warnings. The GitHub editor is 127 chars wide
flake8 $FILES --count --exit-zero --max-complexity=10 --max-line-length=127 --statistics
