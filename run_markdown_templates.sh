#!/usr/bin/env bash

# ---------------------------------------------------
# Update code examples
# ---------------------------------------------------
# For info on mdsnippets, see https://github.com/SimonCropp/MarkdownSnippets

# mise.toml sets the MarkdownSnippets.Tool version, and mise installs it.
# It needs the dotnet SDK: http://go.microsoft.com/fwlink/?LinkID=798306&clcid=0x409

# Maintenance Note:
#   Before updating the pinned version of MarkdownSnippets.Tool to a new
#   pinned version, the new version needs to be installed and run via this
#   this script, and then the python tests in doc/sphinx/tests need to be run.
#
#   This is because, occasionally, updates to MarkdownSnippets.Tool change
#   the hidden comments that it adds to .md files, and this can
#   break doc/sphinx/markdown_conversion.py and therefore result in
#   broken formatting or hyperlinks in ReadTheDocs.
#
#   See https://github.com/approvals/ApprovalTests.cpp/blob/master/doc/BuildingDocumentation.md#top
if ! command -v mise > /dev/null ; then
  echo "mise is not installed"
  exit 0
fi
mise install "dotnet:MarkdownSnippets.Tool" || exit 1
mise exec -- mdsnippets || exit 1

echo "------------------------------------------"
echo "Check the docs ReadTheDocs publishes:"
mise exec -- uv run scripts/check_markdown_conversion.py || exit 1

echo "------------------------------------------"
echo "Custom Markdown linting:"
./fix_markdown.sh | grep -v cmake-build
