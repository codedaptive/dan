"""Runtime.refresh_idle: when an idle session is refreshed, the four commands queue in order, and a missing
command queues none and is logged once."""
import datetime as dt
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import scheduler  # noqa: E402
from codeteam2.store import RUNTIME  # noqa: E402

NOW = 1_800_000_000.0


def iso(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).isoformat().replace("+00:00", "Z")


class Store:
    def __init__(self):
        self.added, self.held = [], {}

    def add(self, channel, sender, kind, recipient, target, body, ride=False):
        self.added.append((target, kind, body))
        return len(self.added)

    def pending(self, k, held=False):
        return self.held.get(k, [])


class RefreshHarness:
    def __init__(self, tmp, monkeypatch):
        self.tmp = tmp
        monkeypatch.setenv("HOME", str(tmp / "home"))
        cwd = tmp / "proj"
        for name in ("skills/refocus/SKILL.md", "commands/prepare-for-compact.md",
                     "commands/recover-from-compact.md"):
            path = cwd / ".claude" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("")
        self.rt = object.__new__(scheduler.Runtime)
        self.rt.team = SimpleNamespace(cfg={})
        self.rt.store = Store()
        self.logs = []
        self.rt.log = self.logs.append
        self.paths = {}
        self.rt.transcript = lambda rec: self.paths.get(rec.get("sid"))
        self.sessions = {"Coord-A": SimpleNamespace(key="Coord-A", display="Coord-A", cwd=cwd)}
        self.st = {"Coord-A": {"sid": "a"}}

    def transcript(self, idle_min, ctx, prompt_min=None):
        p = self.tmp / "a.jsonl"
        last = NOW - idle_min * 60
        recs = []
        if prompt_min is not None:
            recs.append({"type": "user", "timestamp": iso(NOW - prompt_min * 60),
                         "message": {"content": "[codeteam] REQUEST from Orc: x"}})
        recs.append({"type": "assistant", "timestamp": iso(last), "message": {"usage": {
            "input_tokens": 10, "cache_read_input_tokens": ctx - 10, "cache_creation_input_tokens": 0}}})
        recs.append({"type": "system", "subtype": "turn_duration", "timestamp": iso(last)})
        p.write_text("".join(json.dumps(r) + "\n" for r in recs))
        self.paths["a"] = str(p)

    def run(self, status="idle", pending=None, held=()):
        return self.rt.refresh_idle({"Coord-A": status}, pending or {}, self.st, NOW, set(held), self.sessions)


@pytest.mark.parametrize("idle_min, ctx, status, pending, held, state, held_mail, cfg, expected", [
    pytest.param(30, 300_000, "idle", {}, (), {}, {}, {}, [], id="before-50"),
    pytest.param(70, 300_000, "idle", {}, (), {}, {}, {}, [], id="cold"),
    pytest.param(52, 90_000, "idle", {}, (), {}, {}, {}, [], id="small-context"),
    pytest.param(52, 300_000, "working", {}, (), {}, {}, {}, [], id="working"),
    pytest.param(52, 300_000, "idle", {"Coord-A": [(1, NOW, "NOTE", 0)]}, (), {}, {}, {}, [], id="queued-mail"),
    pytest.param(52, 300_000, "idle", {}, (), {}, {"Coord-A": [{"id": 2}]}, {}, [], id="held-mail"),
    pytest.param(52, 300_000, "idle", {}, {"Coord-A"}, {}, {}, {}, [], id="held-session"),
    pytest.param(52, 300_000, "idle", {}, (), {"view": "subagent"}, {}, {}, [], id="view"),
    pytest.param(52, 300_000, "idle", {}, (), {"view": None, "draft_since": NOW - 5}, {}, {}, [], id="draft"),
    pytest.param(52, 300_000, "idle", {}, (), {}, {}, {"refresh_skip": ["Coord-A"]}, [], id="skip-setting"),
    pytest.param(52, 300_000, "idle", {}, (), {}, {}, {"refresh_idle_min": 0}, [], id="disabled"),
    pytest.param(52, 300_000, "idle", {}, (), {}, {}, {"refresh_min_tokens": 400_000}, [], id="minimum-setting"),
    pytest.param(52, 300_000, "idle", {}, (), {}, {}, {}, ["Coord-A"], id="queues-in-order"),
])
def test_refresh_idle(tmp_path, monkeypatch, idle_min, ctx, status, pending, held, state, held_mail, cfg, expected):
    harness = RefreshHarness(tmp_path, monkeypatch)
    harness.transcript(idle_min, ctx)
    harness.st["Coord-A"].update(state)
    harness.rt.store.held.update(held_mail)
    harness.rt.team.cfg = cfg
    assert harness.run(status=status, pending=pending, held=held) == expected
    if expected:
        assert [b.split()[0] for _, _, b in harness.rt.store.added] == [
            "/refocus", "/prepare-for-compact", "/compact", "/recover-from-compact"]
        assert all(k == RUNTIME for _, k, _ in harness.rt.store.added)


def test_refresh_idle_home_commands(tmp_path, monkeypatch):
    harness = RefreshHarness(tmp_path, monkeypatch)
    harness.transcript(52, 300_000)
    for name in ("commands/prepare-for-compact.md", "skills/refocus/SKILL.md"):
        home = tmp_path / "home/.claude" / name
        home.parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "proj/.claude" / name).rename(home)
    assert harness.run() == ["Coord-A"]
    assert [b.split()[0] for _, _, b in harness.rt.store.added] == [
        "/refocus", "/prepare-for-compact", "/compact", "/recover-from-compact"]


def test_refresh_idle_missing_command(tmp_path, monkeypatch):
    harness = RefreshHarness(tmp_path, monkeypatch)
    harness.transcript(52, 300_000)
    (tmp_path / "proj/.claude/commands/prepare-for-compact.md").unlink()
    assert harness.run() == []
    assert harness.rt.store.added == []
    assert "refreshed_at" not in harness.st["Coord-A"]
    assert len(harness.logs) == 1
    assert "Coord-A" in harness.logs[0] and "prepare-for-compact" in harness.logs[0]
    assert harness.run() == []
    assert harness.rt.store.added == []
    assert "refreshed_at" not in harness.st["Coord-A"]
    assert len(harness.logs) == 1


def test_refresh_idle_once_per_stretch(tmp_path, monkeypatch):
    harness = RefreshHarness(tmp_path, monkeypatch)
    harness.transcript(52, 300_000)
    harness.run()
    n = len(harness.rt.store.added)
    harness.transcript(52, 300_000, prompt_min=None)
    assert harness.run() == []
    harness.st["Coord-A"]["refreshed_at"] = NOW - 3 * 3600
    harness.transcript(52, 300_000, prompt_min=120)
    assert harness.run() == ["Coord-A"]
    assert len(harness.rt.store.added) == 2 * n
