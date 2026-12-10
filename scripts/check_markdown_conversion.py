# /// script
# requires-python = ">=3.12"
# dependencies = ["pypandoc"]
# ///
"""
Checks that no mdsnippets markup is visible in the docs ReadTheDocs publishes.

New versions of mdsnippets sometimes change what they write into the .md files.
doc/sphinx/markdown_conversion.py, then pandoc, turn the .md files into the .rst files
that ReadTheDocs publishes. This script runs that same conversion and fails if mdsnippets
markup survives into the .rst. Invisible markup that pandoc drops is fine.

Run it from the repository root, after mdsnippets, with the pandoc version from mise.toml:
    mise exec -- uv run scripts/check_markdown_conversion.py
"""
import glob
import os
import re
import sys

sys.path.insert(0, os.getcwd())
from doc.sphinx import markdown_conversion  # noqa: E402

SUBDIRS = ['', 'how_tos', 'explanations', 'reference']  # the same folders markdown_conversion converts

LEFTOVERS = re.compile(
    r"<!-- *(snippet|endsnippet|include|end include|toc|endtoc)\b"
    r"|snippet-"
    r"|Snippet source file|Start of snippet|File snippet"
    r"|^\s*anchor\s*$",
    re.IGNORECASE)


def main() -> int:
    problems = []
    for subdir in SUBDIRS:
        for path in sorted(glob.glob(os.path.join('doc', subdir, '*.md'))):
            if path.endswith('.include.md'):
                continue
            with open(path) as f:
                _, rst = markdown_conversion.convert_markdown_text_to_restructured_text(f.read(), subdir)
            for line_number, line in enumerate(rst.splitlines(), 1):
                if LEFTOVERS.search(line):
                    problems.append(f'{path} (.rst line {line_number}): {line.strip()}')

    if problems:
        print('mdsnippets markup is visible in the ReadTheDocs version of the docs.')
        print('Update doc/sphinx/markdown_conversion.py; see the maintenance note in run_markdown_templates.sh.')
        for problem in problems:
            print(f'  {problem}')
        return 1
    print('Markdown conversion check: no mdsnippets markup in the ReadTheDocs docs.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
