# codechi:test zut
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.integration.git_blob_at import git_blob_at
from dan.model.process import Result


@pytest.mark.parametrize("listing,blob,expected", [
    pytest.param(Result(0, b"100644 blob abc123\tCargo.lock\0"),
                 Result(0, b'name = "x"\n'), ('name = "x"\n', None), id="utf8"),
    pytest.param(Result(0, b"100644 blob abc123\tCargo.lock\0"),
                 Result(0, b"\xff\xfe lock"), (None, "unreadable"), id="invalid-utf8"),
    pytest.param(Result(0, b"100644 blob abc123\tother.lock\0"),
                 Result(0), (None, "missing"), id="missing"),
    pytest.param(Result(0, b"100644 blob abc123\tCargo.lock\0"),
                 Result(1), (None, "unreadable"), id="cat-file-fails"),
    pytest.param(Result(1), Result(0), (None, "unreadable"), id="ls-tree-fails"),
])
def test_git_blob_at(listing, blob, expected):
    proc = FakeProc(FakeClock())
    responses = {
        ("git", "--literal-pathspecs", "ls-tree", "-z", "HEAD", "--", "Cargo.lock"): listing,
        ("git", "cat-file", "blob", "abc123"): blob,
    }
    proc.programs["git"] = lambda call: (0, responses[call.argv])
    assert git_blob_at(Path("/repo"), "HEAD", "Cargo.lock", SimpleNamespace(proc=proc)) == expected
