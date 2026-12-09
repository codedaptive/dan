"""The v5.5 comment-only landing and publication decisions."""
import contextlib
import importlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

setup = importlib.import_module("land-v55-setup")

os.environ["CODETEAM_QUEUE_DIR"] = str(Path(tempfile.mkdtemp(prefix="land-queue-")) / "queue")
ROOT = Path(__file__).resolve().parents[3]
existing = setup.load_entry("refused_publish", ROOT / "tests/unit/land-v55-refused-publish.py", run=None)
cl = existing.cl


@pytest.fixture
def world(tmp_path, monkeypatch):
    root = tmp_path / "team"
    folder = root / "jj-integration"
    folder.mkdir(parents=True)
    (root / "zwt" / "app").mkdir(parents=True)
    land = root / "land"
    land.mkdir()
    cfg = land / "jj-config.toml"
    cfg.write_text("")
    team = SimpleNamespace(v55=True, zones={"app": []}, m={"base": "main"}, integration="integration",
                           c=lambda key, default: default, notify=Mock(), repo=tmp_path, root=root, dir=land,
                           manifest=tmp_path / "team.toml", cfg={})
    jj = existing.FakeHistory()
    jj.bookmarks = {"main": "E", "integration": "E"}
    monkeypatch.setattr(cl.codeteam_jj, "history", lambda: "ccwuji")
    monkeypatch.setattr(cl.codeteam_jj, "subprocess", SimpleNamespace(
        run=Mock(side_effect=AssertionError("unexpected subprocess")), DEVNULL=subprocess.DEVNULL))
    for name in ("resolve_revision", "publish", "reset_integration", "land"):
        monkeypatch.setattr(cl.codeteam_jj, name, getattr(jj, name))
    monkeypatch.setattr(cl, "Lock", lambda team: contextlib.nullcontext())
    monkeypatch.setattr(cl, "jj_config", lambda team: cfg)
    monkeypatch.setattr(cl, "integration_folder", lambda team, cfg: folder)
    monkeypatch.setattr(cl, "current_positions", lambda team: {
        "refs/heads/main": jj.bookmarks["main"], "refs/heads/integration": jj.bookmarks["integration"]})
    monkeypatch.setattr(cl, "zone_squash", lambda team, zone, cfg: "fullchange")
    monkeypatch.setattr(cl, "check_landing_approval", Mock())
    monkeypatch.setattr(cl, "add_evidence", Mock())
    monkeypatch.setattr(cl, "landing_list", Mock(return_value=[]))
    monkeypatch.setattr(cl, "move_zones_onto", Mock())
    monkeypatch.setattr(cl.codeteam_jj, "zit_lock", lambda *args, **kwargs: contextlib.nullcontext())
    monkeypatch.setattr(cl, "git", lambda repo, *args, **kwargs: SimpleNamespace(
        returncode=0, stderr="", stdout=jj.resolve(args[1].removeprefix("refs/heads/")) + "\n"
        if args[0] == "rev-parse" else ""))
    monkeypatch.setattr(cl, "_blob", Mock())
    (land / cl.POSITIONS_FILE).write_text(json.dumps({"refs": {"refs/heads/main": "E", "refs/heads/integration": "E"}}))
    return SimpleNamespace(team=team, jj=jj, folder=folder, cfg=cfg)


def land(world):
    cl.cmd_land_change(world.team, SimpleNamespace(change="fullchange"))


def published_rows(world):
    path = world.team.dir / cl.PUBLISHED_FILE
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


COMMENT_ONLY_ROW = {"commit": "M2", "change_id": "fullchange", "zone": "app", "landed": "M2",
                    "no_build": "comment-only: no build, no tests"}


def assert_published_row(world, expected):
    rows = published_rows(world)
    assert len(rows) == 1
    assert "time" in rows[0]
    assert {key: value for key, value in rows[0].items() if key != "time"} == expected


def test_code_change_waits_for_verdict(world):
    with patch.object(cl, "comment_only_squash", return_value=False, create=True) as detector, \
            patch.object(cl, "publish_landing", wraps=cl.publish_landing) as publish:
        land(world)
    detector.assert_called_once_with(world.team, "S")
    rec = json.loads((world.team.dir / cl.LANDING_FILE).read_text())
    assert "no_build" not in rec
    assert world.jj.bookmarks["main"] == "E"
    assert published_rows(world) == []
    publish.assert_not_called()


def test_landing_list_runs_before_comment_only_publish(world):
    events = []
    cl.landing_list.side_effect = lambda *args: events.append("list") or []
    publish = cl.publish_landing
    def observe_publish(*args, **kwargs):
        events.append("publish")
        return publish(*args, **kwargs)
    with patch.object(cl, "comment_only_squash", return_value=True, create=True), \
            patch.object(cl, "publish_landing", side_effect=observe_publish):
        land(world)
    cl.landing_list.assert_called_once_with(world.team, world.folder, "E", "M2")
    assert events == ["list", "publish"]


def test_unreadable_squash_waits_for_verdict(world, monkeypatch):
    monkeypatch.setattr(cl, "comment_only", Mock(side_effect=OSError("unreadable")))
    land(world)
    rec = json.loads((world.team.dir / cl.LANDING_FILE).read_text())
    assert "no_build" not in rec
    assert world.jj.bookmarks["main"] == "E"
    assert published_rows(world) == []


def test_published_record_omits_absent_no_build(world):
    world.jj.bookmarks["integration"] = "M1"
    rec = {"change_id": "fullchange", "commit": "S", "zone": "app", "position": "M1", "base": "E", "changed": []}
    (world.team.dir / cl.LANDING_FILE).write_text(json.dumps(rec))
    cl.publish_landing(world.team, "fullchange", rec, world.folder, world.cfg)
    assert_published_row(world, {"commit": "M1", "change_id": "fullchange", "zone": "app", "landed": "M1"})


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
