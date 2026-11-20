"""Approved v5.5 squashes appear after the existing landing queue."""
import importlib.machinery
import importlib.util
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader(
    "cl_waiting_squashes", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def test_waiting_squashes_formats_approval_records_in_batch_order(monkeypatch, tmp_path):
    team = SimpleNamespace(dir=tmp_path)
    cfg = tmp_path / "jj-config"
    monkeypatch.setattr(cl, "jj_config", lambda actual: cfg)
    monkeypatch.setattr(cl, "batch_queue", lambda actual, config: ["zchange", "achange"] if actual is team and config == cfg else [])
    records = {
        "zchange": {"approved": "2026-11-20T10:00:00Z", "commit_id": "commit-z"},
        "achange": {"approved": "2026-11-20T11:00:00Z", "commit_id": "commit-a"},
    }
    monkeypatch.setattr(cl, "approval_record", lambda actual, change: records[change] if actual is team else {})
    assert cl.waiting_squashes(team) == [
        "zchange  approved 2026-11-20T10:00:00Z at commit-z  waits for land-change",
        "achange  approved 2026-11-20T11:00:00Z at commit-a  waits for land-change",
    ]


def test_waiting_squashes_empty_batch(monkeypatch, tmp_path):
    team = SimpleNamespace(dir=tmp_path)
    monkeypatch.setattr(cl, "jj_config", lambda team: tmp_path / "cfg")
    monkeypatch.setattr(cl, "batch_queue", lambda team, cfg: [])
    monkeypatch.setattr(cl, "approval_record", Mock(side_effect=AssertionError("no approval to read")))
    assert cl.waiting_squashes(team) == []


@pytest.fixture
def queue_team(tmp_path, monkeypatch):
    (tmp_path / "queue").mkdir()
    monkeypatch.setattr(cl, "prune_queue", lambda team: None)
    return SimpleNamespace(dir=tmp_path, v55=True)


def test_v55_queue_shows_waiting_squashes_without_queue_empty(queue_team, monkeypatch, capsys):
    monkeypatch.setattr(cl, "waiting_squashes", lambda team: [
        "zchange  approved 2026-11-20T10:00:00Z at commit-z  waits for land-change",
        "achange  approved 2026-11-20T11:00:00Z at commit-a  waits for land-change",
    ], raising=False)
    cl.cmd_queue(queue_team, SimpleNamespace())
    assert capsys.readouterr().out == (
        "zchange  approved 2026-11-20T10:00:00Z at commit-z  waits for land-change\n"
        "achange  approved 2026-11-20T11:00:00Z at commit-a  waits for land-change\n"
    )


def test_v55_queue_appends_squashes_after_v54_entries(queue_team, monkeypatch, capsys):
    (queue_team.dir / "queue" / "0-first.json").write_text(json.dumps({"queued": "yesterday", "wos": ["wo-old"]}))
    monkeypatch.setattr(cl, "waiting_squashes", lambda team: ["change waits for land-change"], raising=False)
    cl.cmd_queue(queue_team, SimpleNamespace())
    assert capsys.readouterr().out == (
        "0-first  prio next  yesterday  wo-old\n"
        "change waits for land-change\n"
    )


def test_v55_queue_empty_only_when_both_queues_empty(queue_team, monkeypatch, capsys):
    monkeypatch.setattr(cl, "waiting_squashes", lambda team: [], raising=False)
    cl.cmd_queue(queue_team, SimpleNamespace())
    assert capsys.readouterr().out == "queue empty\n"


def test_v54_queue_does_not_look_up_v55_squashes(queue_team, monkeypatch, capsys):
    queue_team.v55 = False
    waiting = Mock(side_effect=AssertionError("v5.4 must not query v5.5 squashes"))
    monkeypatch.setattr(cl, "waiting_squashes", waiting, raising=False)
    monkeypatch.setattr(cl, "batch_queue", Mock(side_effect=AssertionError("must not query jj")))
    cl.cmd_queue(queue_team, SimpleNamespace())
    assert capsys.readouterr().out == "queue empty\n"
    waiting.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
