"""Published zone moves do not hold the landing lock."""
import fcntl
import importlib
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

support = importlib.import_module("land-v55-landing")
landing = support.landing
cl, jj = support.cl, support.jj


@pytest.mark.parametrize("operation", ["pass", "fail-publishes", "comment-only"])
def test_published_moves_release_landing_lock(landing, monkeypatch, operation):
    support.publish_fake(monkeypatch)
    observed = []

    def probe(*args, **kwargs):
        with (landing.team.dir / "lock").open("a") as handle:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                observed.append(False)
            else:
                observed.append(True)
                fcntl.flock(handle, fcntl.LOCK_UN)

    monkeypatch.setattr(cl, "move_zones_onto", Mock(side_effect=probe))
    if operation == "comment-only":
        support.approve(landing)
        support.squash(landing)
        monkeypatch.setattr(jj, "land", Mock(return_value=jj.Landing(True, "mergecommit", (), ())))
        raw = ":100644 100644 old new M\0docs/notes.md\0"
        cl.git.side_effect = lambda *args, **kwargs: SimpleNamespace(
            stdout=raw if args[1:3] == ("diff", "--raw") else "", stderr="", returncode=0
        )
        result = support.invoke(landing, "land-change", "X")
    else:
        support.pending(landing, [])
        args = ("land-verdict", "X", "pass") if operation == "pass" else (
            "land-verdict", "X", "fail", "--failure", "unplaced failure"
        )
        result = support.invoke(landing, *args)

    assert result == 0
    assert observed == [True]
