# codechi:test zit
"""The provenance hook's pure command decisions (D549 and D557)."""
import json

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.hooks.effort_mode.model_from_transcript import model_from_transcript
from dan.hooks.provenance.transcript_model import transcript_model
from dan.hooks.session import Session
from dan.testing.hooks import hook_inputs
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
from dan.hooks.provenance.add_trailers import add_trailers
from dan.hooks.provenance.commit_dir import commit_dir
from dan.hooks.provenance.is_commit import is_commit
provenance = SimpleNamespace(add_trailers=add_trailers, commit_dir=commit_dir, is_commit=is_commit)

ADD = " --trailer 'Agent: lead'"
HEREDOC = "cat > f.py <<'EOF'\nx = 1    # a write from inside the harness (git commit)\nEOF\n"


@pytest.mark.parametrize("command, expected", [
    ("git commit -m x", True),
    ("git -C /w/tree commit -m x", True),
    ("cd /w/tree && git commit", True),
    ("git commit-tree 360941d0 -p e2af4146 -m 'feat(scan): x'", False),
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
    assert provenance.commit_dir(Session(**hook_inputs()), command, "/cwd") == expected


@pytest.mark.parametrize("content, expected", [
    pytest.param("before\u2028after", "claude-new", id="unicode-separator"),
    pytest.param("before after", "claude-new", id="control"),
])
def test_transcript_model(content, expected):
    files = FakeFiles(clock=FakeClock())
    records = [
        {"type": "assistant", "message": {"model": "claude-old"}},
        {"type": "assistant", "message": {"content": content, "model": "claude-new"}},
    ]
    files.write("/transcript.jsonl", ("\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n").encode())
    ctx = Session(**hook_inputs(files=files))
    assert transcript_model(ctx, {"transcript_path": "/transcript.jsonl"}) == expected


@pytest.mark.parametrize("content, expected", [
    pytest.param("before\u2028after", "claude-new", id="unicode-separator"),
    pytest.param("before after", "claude-new", id="control"),
])
def test_model_from_transcript(content, expected):
    files = FakeFiles(clock=FakeClock())
    records = [
        {"type": "assistant", "message": {"model": "claude-old"}},
        {"type": "assistant", "message": {"content": content, "model": "claude-new"}},
    ]
    files.write("/transcript.jsonl", ("\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n").encode())
    ctx = Session(**hook_inputs(files=files))
    assert model_from_transcript(ctx, "/transcript.jsonl") == expected
