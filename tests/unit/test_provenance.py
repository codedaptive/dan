"""The provenance hook's pure command decisions (D549 and D557)."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share" / "claude-hooks"))
from provenance_hook.add_trailers import add_trailers
from provenance_hook.commit_dir import commit_dir
from provenance_hook.is_commit import is_commit
provenance = SimpleNamespace(add_trailers=add_trailers, commit_dir=commit_dir, is_commit=is_commit)

ADD = " --trailer 'Agent: lead'"
HEREDOC = "cat > f.py <<'EOF'\nx = 1    # a write from inside the harness (git commit)\nEOF\n"


@pytest.mark.parametrize("command, expected", [
    ("git commit -m x", True),
    ("git commit --amend --no-edit", True),
    ("git -C /w/tree commit -m x", True),
    ("cd /w/tree && git commit", True),
    ("git commit-tree 360941d0 -p e2af4146 -m 'feat(scan): x'", False),
    ("git commit-graph write --reachable", False),
    ("git log --grep commit", False),
    ("git -C /w/tree commit-tree t -p p -m m", False),
    (HEREDOC, False),
    ('echo "then git commit -m x"', False),
    ("codeteam2 say m general Orc NOTE Coord 'the old hook garbled git commit text'", False),
    ("ls  # git commit later", False),
    ("cat <<-END\n\tgit commit -m x\n\tEND\n", False),
    ("git add f\ngit commit -m x", True),
    ("(cd /w; git commit -m x)", True),
    ("if true; then git commit -m x; fi", True),
    ("GIT_AUTHOR_NAME=a git commit -m x", True),
    ("/usr/bin/git commit -m x", True),
    (HEREDOC + "git commit -m x", True),
])
def test_is_commit(command, expected):
    assert provenance.is_commit(command) is expected


@pytest.mark.parametrize("command, expected", [
    ("git commit -m x", "git commit --trailer 'Agent: lead' -m x"),
    ("git -C /w commit --amend", "git -C /w commit --trailer 'Agent: lead' --amend"),
    ("git commit --trailer 'Model: mine' -m x", "git commit --trailer 'Agent: lead' -m x"),
    ("git commit-tree 360941d0 -p e2af4146 -m 'feat(scan): x'", "git commit-tree 360941d0 -p e2af4146 -m 'feat(scan): x'"),
    ('echo "git commit" && git commit -m x', 'echo "git commit" && git commit --trailer \'Agent: lead\' -m x'),
    (HEREDOC + "git commit -m x", HEREDOC + "git commit --trailer 'Agent: lead' -m x"),
    ('git commit -m "say git commit"', 'git commit --trailer \'Agent: lead\' -m "say git commit"'),
])
def test_add_trailers(command, expected):
    assert provenance.add_trailers(command, ADD) == expected


@pytest.mark.parametrize("command, expected", [
    ("git -C /w/tree commit -m x", "/w/tree"),
    ("cd /w/tree && git commit -m x", "/w/tree"),
    ("echo 'git -C /elsewhere commit' && git -C /w/tree commit -m x", "/w/tree"),
    ("cd /w/tree && echo 'cd /other' && git commit -m x", "/w/tree"),
])
def test_commit_dir(command, expected):
    assert provenance.commit_dir(command, "/cwd") == expected
