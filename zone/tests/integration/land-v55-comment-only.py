"""The v5.5 comment-only landing and publication decisions."""
import contextlib
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

os.environ["CODETEAM_QUEUE_DIR"] = str(Path(tempfile.mkdtemp(prefix="land-queue-")) / "queue")
ROOT = Path(__file__).resolve().parents[3]
loader = importlib.machinery.SourceFileLoader("refused_publish", str(ROOT / "tests/unit/land-v55-refused-publish.py"))
spec = importlib.util.spec_from_loader(loader.name, loader)
existing = importlib.util.module_from_spec(spec)
loader.exec_module(existing)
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
    jj = existing.FakeJj()
    jj.bookmarks = {"main": "E", "integration": "E"}
    monkeypatch.setattr(cl.codeteam_jj, "subprocess", SimpleNamespace(run=jj.run, DEVNULL=subprocess.DEVNULL))
    monkeypatch.setattr(cl, "Lock", lambda team: contextlib.nullcontext())
    monkeypatch.setattr(cl, "jj_config", lambda team: cfg)
    monkeypatch.setattr(cl, "integration_folder", lambda team, cfg: folder)
    monkeypatch.setattr(cl, "current_positions", lambda team: {
        "refs/heads/main": jj.bookmarks["main"], "refs/heads/integration": jj.bookmarks["integration"]})
    monkeypatch.setattr(cl, "zone_squash", lambda team, zone, cfg: "fullchange")
    monkeypatch.setattr(cl, "check_landing_approval", Mock())
    monkeypatch.setattr(cl, "landing_list", Mock(return_value=[]))
    monkeypatch.setattr(cl, "move_zones_onto", Mock())
    monkeypatch.setattr(cl.codeteam_jj, "zit_lock", lambda *args, **kwargs: contextlib.nullcontext())
    monkeypatch.setattr(cl, "git", Mock(return_value=SimpleNamespace(returncode=0, stdout="")))
    monkeypatch.setattr(cl, "_blob", Mock())
    (land / cl.POSITIONS_FILE).write_text(json.dumps({"refs": {"refs/heads/main": "E", "refs/heads/integration": "E"}}))
    return SimpleNamespace(team=team, jj=jj, folder=folder, cfg=cfg)


def land(world):
    cl.cmd_land_change(world.team, SimpleNamespace(change="fullchange"))


def published_rows(world):
    path = world.team.dir / cl.PUBLISHED_FILE
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


COMMENT_ONLY_ROW = {"commit": "M2", "change_id": "fullchange", "zone": "app",
                    "no_build": "comment-only: no build, no tests"}


def assert_published_row(world, expected):
    rows = published_rows(world)
    assert len(rows) == 1
    assert "time" in rows[0]
    assert {key: value for key, value in rows[0].items() if key != "time"} == expected


def test_comment_only_publishes_immediately(world):
    with patch.object(cl, "comment_only_squash", return_value=True, create=True):
        land(world)
    assert not (world.team.dir / cl.LANDING_FILE).exists()
    assert world.jj.bookmarks["main"] == world.jj.bookmarks["integration"] == "M2"
    assert_published_row(world, COMMENT_ONLY_ROW)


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


def test_comment_only_record_and_output_text(world, capsys):
    with patch.object(cl, "comment_only_squash", return_value=True, create=True):
        land(world)
    assert_published_row(world, COMMENT_ONLY_ROW)
    assert "comment-only: no build, no tests" in capsys.readouterr().out.splitlines()


def test_landing_list_runs_before_comment_only_publish(world):
    events = []
    cl.landing_list.side_effect = lambda *args: events.append("list") or []
    publish = cl.publish_landing
    def observe_publish(*args):
        events.append("publish")
        return publish(*args)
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
    assert_published_row(world, {"commit": "M1", "change_id": "fullchange", "zone": "app"})


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
