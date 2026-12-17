# codechi:test zut

import pytest

from dan.hooks.zone_guard import orc_rewrites_worktree


@pytest.mark.parametrize("sub, rest, expected", [
    ("clean", [], True),
    ("clean", ["-fd"], True),
    ("clean", ["--dry-run"], False),
    ("clean", ["-fdn"], False),
    ("clean", ["--name"], True),
    ("clean", ["--", "-n"], True),
    ("reset", [], False),
    ("reset", ["--hard"], True),
    ("reset", ["--merge"], True),
    ("reset", ["--keep"], True),
    ("reset", ["--", "--hard"], False),
    ("checkout", ["--hard"], False),
])
def test_rewriting_commands_and_options(sub, rest, expected):
    assert orc_rewrites_worktree.orc_rewrites_worktree(sub, rest) is expected
