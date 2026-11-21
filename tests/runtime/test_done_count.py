import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share/claude-hooks"))
from done_count import done_count


REAL_ORDER_SECTION = """## Done when
- A PreToolUse hook on the Agent (and Task) call whose subagent_type is `request-lead`, in share/claude-hooks/
  (a small script, plus small modules named after their one public symbol: small-files rule).
- The text counted is the prompt; when the prompt names an order file under a `ledger/orders/` folder instead of holding a
  done list, the hook reads that file.
- Done item = a top-level list line (`- `, `* `, `1. `) under a heading whose first word is `Done` (`## Done`,
  `## Done when`, `## Done means`, `**Done when:**`), up to the next heading. An indented line belongs to the item above.
  An item starting "Nothing else" is not counted. A paragraph with no list is no list.
- It prints one line to the coordinator beside the call: `done items: N`, or with none
  `NO DONE LIST: this order names no done items`. The call always goes ahead: the hook never refuses, and an error inside it
  also lets the call through.
- It appends one line per start to `<land dir>/done-lists.jsonl`: time, zone, the brief's first heading, N. Find the
  land dir the landing tool already uses (bin/codeteam-land / the manifest's [land]); do not invent a path. If it
  cannot be found, the hook still prints and does not refuse.
- Tests: one table test of the counter with the cases as rows (each heading form, an indented line, "Nothing else", a
  paragraph, no heading, a prompt that names an order file); one test that the call is never refused (hook as a
  subprocess, under tests/runtime/integration/).
- The hand-back gives the settings.json PreToolUse entry (Orc routes it to creator after the promote, hook path on our
  checkout), and states how its output reaches the coordinator (which hook output channel shows beside the call).
- Nothing else. Commits end `Request: done-list-count`.
"""


@pytest.mark.parametrize("case,prompt,files,expected", [
    ("done", "## Done\n- one\n- two\n", {}, 2),
    ("done-when", "## Done when\n- one\n", {}, 1),
    ("done-means", "## Done means\n- one\n- two\n- three\n", {}, 3),
    ("bold", "**Done when:**\n- one\n- two\n", {}, 2),
    ("numbered", "# Done\n1. one\n23. two\n", {}, 2),
    ("asterisk", "### Done\n* one\n* two\n", {}, 2),
    ("indented", "## Done\n- one\n  - child\n\t* child\n    1. child\n- two\n", {}, 2),
    ("nothing-else", "## Done\n- one\n- Nothing else is needed\n", {}, 1),
    ("paragraph", "## Done when\nA paragraph without a list.\n", {}, 0),
    ("no-heading", "- one\n- two\n", {}, 0),
    ("steps", "## Steps\n- one\n", {}, 0),
    ("next-markdown-heading", "## Done\n- one\n## Steps\n- two\n", {}, 1),
    ("next-bold-heading", "## Done\n- one\n**Steps:**\n- two\n", {}, 1),
    ("donee", "## Donee\n- one\n", {}, 0),
    ("undone", "## Undone\n- one\n", {}, 0),
    ("several-sections", "## Done\n- one\n## Steps\n- ignored\n**Done means:**\n* two\n1. three\n", {}, 3),
    ("order", "Read /x/ledger/orders/a.md", {"/x/ledger/orders/a.md": "## Done\n- one\n- two\n- three\n"}, 3),
    ("backtick-order", "Read `/x/ledger/orders/a.md`.", {"/x/ledger/orders/a.md": "## Done\n- one\n- two\n"}, 2),
    ("quoted-parenthesized-order", "Read ('/x/ledger/orders/a.md');", {"/x/ledger/orders/a.md": "## Done\n- one\n"}, 1),
    ("missing-order", "Read /x/ledger/orders/missing.md", {}, 0),
    ("prompt-wins", "Read /x/ledger/orders/a.md\n## Done\n- prompt\n", {"/x/ledger/orders/a.md": "## Done\n- one\n- two\n"}, 1),
    ("real-order", REAL_ORDER_SECTION, {}, 7),
], ids=lambda value: value if isinstance(value, str) and "\n" not in value and len(value) < 30 else None)
def test_done_count_table(case, prompt, files, expected):
    def read(path):
        if path not in files:
            raise FileNotFoundError(path)
        return files[path]

    assert done_count(prompt, read) == expected, case
