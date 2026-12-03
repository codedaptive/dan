"""Unit contracts for dropping an approval (drop_approval) and a withdrawn squash's review (drop_squash_review)."""
import importlib
import subprocess
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_v55_drop_squash_review")

TEAM = SimpleNamespace(dir=Path("/team"))


@pytest.fixture
def removed(monkeypatch):
    seen = []
    monkeypatch.setattr(Path, "unlink", lambda path, *, missing_ok=False: seen.append((path, missing_ok)))
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("unexpected subprocess"))
    return seen


def test_drop_approval_removes_each_record_of_the_zone_missing_ok(tmp_path, monkeypatch, removed):
    team = SimpleNamespace(dir=tmp_path)  # drop_approval's approvals lock file lives in the team folder
    monkeypatch.setattr(cl, "zone_approvals", Mock(return_value=[(Path("/team/approvals/C.json"), {"zone": "app"}),
                                                                 (Path("/team/approvals/old.json"), {"commit_id": "C"})]))
    assert cl.drop_approval(team, "app", "C") is None
    cl.zone_approvals.assert_called_once_with(team, "app", "C")
    assert removed == [(Path("/team/approvals/C.json"), True), (Path("/team/approvals/old.json"), True)]


def test_drop_squash_review_drops_the_approval_and_the_sent_back_record(monkeypatch, removed):
    monkeypatch.setattr(cl, "drop_approval", Mock())
    # Where the unlink holds the approvals lock is land-v55-rerecord-under-approvals-lock.py's; /team is no folder.
    monkeypatch.setattr(cl, "approvals_lock", lambda _team: nullcontext())
    assert cl.drop_squash_review(TEAM, "app", "C", "ID") is None
    cl.drop_approval.assert_called_once_with(TEAM, "app", "C")
    assert removed == [(Path("/team/sent-back/ID.json"), True)]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
