"""Stamp timing for the two history backends."""
import importlib
import json
import subprocess
import sys
from types import SimpleNamespace

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_stamp_timing")


def owing_team(tmp_path):
    """A v5.5 team with docs on and one published row no stamp covers, so only the history check stops a stamp."""
    team = SimpleNamespace(v55=True, cfg={"docs": {"enabled": True}}, dir=tmp_path / "team", repo=tmp_path / "repo")
    team.dir.mkdir()
    (team.dir / cl.PUBLISHED_FILE).write_text(json.dumps({"change_id": "C1", "zone": "a",
        "time": "2026-01-01T00:00:00Z", "commit": "T", "landed": "L"}) + "\n")
    (tmp_path / "folder").mkdir()
    return team


def test_stamp_after_publish_ccwuji(tmp_path, monkeypatch):
    monkeypatch.setattr(cl.codeteam_jj, "history", lambda: "ccwuji")
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: pytest.fail("unexpected subprocess"))
    monkeypatch.setattr(cl, "cut_publish_stamp", lambda *a, **kw: pytest.fail("stamped after publish"))
    team = owing_team(tmp_path)
    assert cl.stamp_after_publish(team, {"position": "T"}, tmp_path / "folder", tmp_path / "cfg", "T") is None
    assert not (team.dir / cl.STAMPS_FILE).exists()


def test_stamp_in_landing_jj(tmp_path, monkeypatch):
    monkeypatch.setattr(cl.codeteam_jj, "history", lambda: "jj")
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: pytest.fail("unexpected subprocess"))
    monkeypatch.setattr(cl.codeteam_jj, "commit_files", lambda *a, **kw: pytest.fail("stamped in the landing"))
    team = owing_team(tmp_path)
    assert cl.stamp_in_landing(team, {"base": "T", "position": "P"}, tmp_path / "folder", tmp_path / "cfg") is None
    assert not (team.dir / cl.STAMPS_FILE).exists()
    assert list((tmp_path / "folder").iterdir()) == []


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
