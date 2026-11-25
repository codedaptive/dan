"""Join an open request after squashing two edits to the same file."""
import importlib
from pathlib import Path

import pytest

setup = importlib.import_module("land-v55-setup")

_root = Path(__file__).resolve().parents[3]
_helpers = setup.load_entry("join_after_squash_sandbox", _root / "tests/integration/test_land_v55_real.py", run=None)
TeamSandbox = _helpers.TeamSandbox
repository_seed = _helpers.repository_seed
sandbox = _helpers.sandbox
pytestmark = _helpers.pytestmark


@pytest.mark.parametrize("previous_conflict", [False, True], ids=["join", "after-conflicted-join"])
def test_join_after_squash_past_open_folder(sandbox: TeamSandbox, previous_conflict: bool) -> None:
    box = sandbox
    for name, content in (("first", "first joined edit\n"), ("second", "second joined edit\n")):
        _helpers.commit_request(box, name, "app/a.txt", content)
        box.land("join", name)
    request = box.cut("still-open")
    box.land("squash", "app", "-m", "squash past open request")
    (request / "app/open.txt").write_text("open request edit\n")
    box.jj("commit", "-m", "open request work", cwd=request)
    change = box.jj("log", "--no-graph", "-r", "@-", "-T", "change_id", cwd=request).stdout

    if previous_conflict:
        box.jj("rebase", "-b", "@-", "-o", "zone/app", cwd=request)
        assert box.jj("log", "--no-graph", "-r", "(zone/app..@-) & conflicts()", "-T", "commit_id", cwd=request).stdout

    moved = box.land("join", "still-open", expected=3)
    assert "conflict" not in (moved.stdout + moved.stderr).lower()
    joined = box.land("join", "still-open")
    assert joined.stdout == "joined still-open: zone/app\n"
    assert "conflict" not in (joined.stdout + joined.stderr).lower()
    assert box.jj("log", "--no-graph", "-r", "zone/app", "-T", "change_id").stdout == change
    for path, content in (("app/a.txt", "second joined edit\n"), ("app/open.txt", "open request edit\n")):
        assert box.jj("file", "show", "-r", "zone/app", path).stdout == content
    assert box.jj("log", "--no-graph", "-r", "::zone/app & conflicts()", "-T", "commit_id").stdout == ""
    assert box.jj("log", "--no-graph", "-r", "divergent()", "-T", "commit_id").stdout == ""
