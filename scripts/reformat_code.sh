#!/usr/bin/env bash

# Force execution to halt if there are any errors in this script:
set -e
set -o pipefail

# Formats the code the way the GitHub Actions build does.
# mise.toml pins the clang-format version; see the comment there for why it isn't 9 like CI.
if ! command -v mise > /dev/null ; then
  echo "mise is not installed"
  exit 0
fi
CLANG_FORMAT=(mise exec -- clang-format)

# Run from the project root, wherever this script is called from
cd "$(dirname "$0")/.."

for source_dir in ApprovalTests examples tests ; do
  echo "$source_dir"
  find "$source_dir" \( -name '*.h' -o -name '*.hpp' -o -name '*.cpp' \) -print0 | xargs -0 "${CLANG_FORMAT[@]}" -i
done
