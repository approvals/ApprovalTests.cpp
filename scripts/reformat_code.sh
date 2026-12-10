#!/usr/bin/env bash

# Force execution to halt if there are any errors in this script:
set -e
set -o pipefail

# Formats the code the way the GitHub Actions build does.
# CI uses clang-format 9, which has no macOS build on PyPI.
# clang-format 10 gives the same output on this code base, and uvx runs it without installing anything globally.
CLANG_FORMAT=(uvx --from clang-format==10.0.1 clang-format)

# Run from the project root, wherever this script is called from
cd "$(dirname "$0")/.."

for source_dir in ApprovalTests examples tests ; do
  echo "$source_dir"
  find "$source_dir" \( -name '*.h' -o -name '*.hpp' -o -name '*.cpp' \) -print0 | xargs -0 "${CLANG_FORMAT[@]}" -i
done
