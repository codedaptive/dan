# codechi:test rit
"""Runtime.refresh_idle: when an idle session is refreshed, the four commands queue in order, and a missing
command queues none and is logged once."""
import json
from types import SimpleNamespace

import pytest
from dan.model.mail import RUNTIME  # noqa: E402
from dan.testing import scheduler as loop
from dan.testing.scheduler import utc_stamp as iso

from loop_support import make_runtime

NOW = 1_800_000_000.0


class RefreshHarness:
    def __init__(self, tmp, monkeypatch):
        self.tmp = tmp
        cwd = tmp / "proj"
        for name in ("skills/refocus/SKILL.md", "commands/prepare-for-compact.md",
                     "commands/recover-from-compact.md"):
            path = cwd / ".claude" / name
            loop.files.ensure_folder(path.parent)
            loop.write(path, "")
        self.rt = make_runtime(SimpleNamespace())
        self.rt.team = SimpleNamespace(cfg={}, data=SimpleNamespace(manifest={}))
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
        loop.write(p, "".join(json.dumps(r) + "\n" for r in recs))
        self.paths["a"] = str(p)

    def run(self, status="idle", pending=None, held=()):
        return self.rt.refresh_idle({"Coord-A": status}, pending or {}, self.st, NOW, set(held), self.sessions)


@pytest.mark.parametrize("idle_min, ctx, status, pending, held, state, held_mail, cfg, expected, expected_names", [
    pytest.param(30, 300_000, "idle", {}, (), {}, {}, {}, [], [], id="before-50"),
    pytest.param(70, 300_000, "idle", {}, (), {}, {}, {}, [], [], id="cold"),
    pytest.param(52, 90_000, "idle", {}, (), {}, {}, {}, [], [], id="small-context"),
    pytest.param(52, 300_000, "working", {}, (), {}, {}, {}, [], [], id="working"),
    pytest.param(52, 300_000, "idle", {"Coord-A": [(1, NOW, "NOTE", 0)]}, (), {}, {}, {}, [], [], id="queued-mail"),
    pytest.param(52, 300_000, "idle", {}, (), {}, {"Coord-A": [{"id": 2}]}, {}, [], [], id="held-mail"),
    pytest.param(52, 300_000, "idle", {}, {"Coord-A"}, {}, {}, {}, [], [], id="held-session"),
    pytest.param(52, 300_000, "idle", {}, (), {"view": "subagent"}, {}, {}, [], [], id="view"),
    pytest.param(52, 300_000, "idle", {}, (), {"view": None, "draft_since": NOW - 5}, {}, {}, [], [], id="draft"),
    pytest.param(52, 300_000, "idle", {}, (), {}, {}, {"refresh_skip": ["Coord-A"]}, [], [], id="skip-setting"),
    pytest.param(52, 300_000, "idle", {}, (), {}, {}, {"refresh_idle_min": 0}, [], [], id="disabled"),
    pytest.param(52, 300_000, "idle", {}, (), {}, {}, {"refresh_min_tokens": 400_000}, [], [], id="minimum-setting"),
    pytest.param(52, 300_000, "idle", {}, (), {}, {}, {}, ["Coord-A"],
                 ["/refocus", "/prepare-for-compact", "/compact", "/recover-from-compact"], id="queues-in-order"),
    pytest.param(52, 300_000, "idle", {}, (), {}, {},
                 {"refresh_commands": ["/team-only", "/compact", "/refocus"]}, ["Coord-A"],
                 ["/team-only", "/compact", "/refocus"], id="team-commands-in-order"),
])
def test_refresh_idle(tmp_path, monkeypatch, idle_min, ctx, status, pending, held, state, held_mail, cfg, expected,
                      expected_names):
    harness = RefreshHarness(tmp_path, monkeypatch)
    loop.write(tmp_path / "proj/.claude/commands/team-only.md", "")
    harness.transcript(idle_min, ctx)
    harness.st["Coord-A"].update(state)
    for target, rows in held_mail.items():
        for _ in rows:
            mid = harness.rt.store.add("general", "Orc", "NOTE", target, target, "held")
            harness.rt.store.mark(mid, "held")
    harness.rt.team.cfg = cfg
    assert harness.run(status=status, pending=pending, held=held) == expected
    if expected:
        assert [row["body"].split()[0] for row in harness.rt.store.pending()] == expected_names
        assert all(row["kind"] == RUNTIME for row in harness.rt.store.pending())


def test_refresh_idle_home_commands(tmp_path, monkeypatch):
    harness = RefreshHarness(tmp_path, monkeypatch)
    harness.transcript(52, 300_000)
    for name in ("commands/prepare-for-compact.md", "skills/refocus/SKILL.md"):
        home = tmp_path / "home/.claude" / name
        loop.files.ensure_folder(home.parent)
        loop.files.move_atomic(tmp_path / "proj/.claude" / name, home)
    assert harness.run() == ["Coord-A"]
    assert [row["body"].split()[0] for row in harness.rt.store.pending()] == [
        "/refocus", "/prepare-for-compact", "/compact", "/recover-from-compact"]


def test_refresh_idle_missing_command(tmp_path, monkeypatch):
    harness = RefreshHarness(tmp_path, monkeypatch)
    harness.transcript(52, 300_000)
    loop.files.remove(tmp_path / "proj/.claude/commands/prepare-for-compact.md")
    assert harness.run() == []
    assert harness.rt.store.pending() == []
    assert "refreshed_at" not in harness.st["Coord-A"]
    assert len(harness.logs) == 1
    assert "Coord-A" in harness.logs[0] and "prepare-for-compact" in harness.logs[0]
    assert harness.run() == []
    assert harness.rt.store.pending() == []
    assert "refreshed_at" not in harness.st["Coord-A"]
    assert len(harness.logs) == 1


def test_refresh_idle_once_per_stretch(tmp_path, monkeypatch):
    harness = RefreshHarness(tmp_path, monkeypatch)
    harness.transcript(52, 300_000)
    harness.run()
    n = len(harness.rt.store.rows)
    assert n == 4
    for row in harness.rt.store.pending():
        harness.rt.store.mark(row["id"], "delivered")
    harness.transcript(52, 300_000, prompt_min=None)
    assert harness.run() == []
    harness.st["Coord-A"]["refreshed_at"] = NOW - 3 * 3600
    harness.transcript(52, 300_000, prompt_min=120)
    assert harness.run() == ["Coord-A"]
    assert len(harness.rt.store.rows) == 2 * n
