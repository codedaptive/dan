"""The loop refreshes at the hook's point before delivering waiting mail."""
import datetime as dt
import json
from types import SimpleNamespace

import pytest

from codeteam2 import cli, scheduler
from codeteam2.scheduler import Runtime
from codeteam2.store import RUNTIME, Store
from codeteam2.store import store_add, store_mark
from conftest import FakeHerdr, FakeTeam, integration_module, owned

pytestmark = integration_module
NOW = 1_800_000_000.0
COMPACT = ["/refocus", "/prepare-for-compact",
           "/compact Keep the Refocus report and the handoff above verbatim as the working state. "
           "Summarize everything before them in a few lines.", "/recover-from-compact"]


def stamp(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).isoformat().replace("+00:00", "Z")


@pytest.fixture
def scenario(tmp_path, monkeypatch):
    clock = [NOW]
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("CT_CTX_PREPARE", raising=False)
    monkeypatch.delenv("CODETEAM_CTX_WINDOW", raising=False)
    monkeypatch.setattr(scheduler, "ts", lambda: clock[0])
    monkeypatch.setattr(store_add, "now", lambda: stamp(clock[0]))
    monkeypatch.setattr(store_mark, "now", lambda: stamp(clock[0]))
    commands = tmp_path / ".claude" / "commands"
    commands.mkdir(parents=True)
    for name in ("refocus", "prepare-for-compact", "recover-from-compact"):
        (commands / f"{name}.md").write_text("")
    team = FakeTeam(tmp_path, ["a", "other"])
    team.idle_mode, team.cfg = "compact", {}
    herdr = FakeHerdr({"a": "idle", "other": "working"})
    herdr.screen = "❯ "
    herdr.births["a"] = NOW - 3600
    path = tmp_path / "a.jsonl"
    team.state = {"a": {"sid": "a", "status": "idle", "starting_at": NOW - 3600,
                        "first_turn_seen": True, "transcript": str(path)}, "other": {}}
    owned(herdr, team.state, "a")
    store = Store(tmp_path / "messages.db")
    rt = Runtime(team, log=lambda _: None, herdr=herdr, store=store)
    yield team, rt, herdr, store, path, clock
    store.db.close()


def transcript(path, ctx, age=60, background=False):
    when = stamp(NOW - age)
    records = []
    if background:
        records.append({"type": "assistant", "timestamp": when, "message": {"content": [
            {"type": "tool_use", "id": "toolu_bg", "name": "Bash",
             "input": {"command": "long task", "run_in_background": True}}]}})
    records.extend([
        {"type": "assistant", "timestamp": when, "message": {"usage": {
            "input_tokens": 10, "cache_read_input_tokens": ctx - 10, "cache_creation_input_tokens": 0}}},
        {"type": "system", "subtype": "turn_duration", "timestamp": when},
    ])
    path.write_text("".join(json.dumps(record) + "\n" for record in records))


def append_record(path, record):
    with path.open("a") as f:
        f.write(json.dumps(record) + "\n")


@pytest.mark.parametrize("context,refresh", [
    pytest.param(140_000, True, id="at-point-mail-waits"),
    pytest.param(139_999, False, id="below-point-mail-delivered"),
])
def test_tick_refresh_before_mail(scenario, context, refresh):
    team, rt, herdr, store, path, clock = scenario
    transcript(path, context)
    mail = store.add("general", "Orc", "NOTE", "Coord-a", "a", "hi")
    rt.tick()
    if not refresh:
        assert store.get(mail)["state"] == "delivered"
        assert len(herdr.prompts) == 1 and "hi" in herdr.prompts[0][1]
        return
    assert [text for _, text in herdr.prompts] == [COMPACT[0]]
    assert [store.get(mid)["body"] for mid in team.state["a"]["refresh_mids"]] == COMPACT
    assert store.get(mail)["state"] == "queued"
    for index in range(len(COMPACT)):
        assert [text for _, text in herdr.prompts] == COMPACT[:index + 1]
        assert store.get(mail)["state"] == "queued"
        clock[0] += 1
        herdr.status["a"] = "working"
        rt.tick()
        assert store.get(mail)["state"] == "queued"
        clock[0] += 1
        append_record(path, {"type": "system", "subtype": "turn_duration", "timestamp": stamp(clock[0])})
        herdr.status["a"] = "idle"
        rt.tick()
    assert store.get(mail)["state"] == "delivered"
    assert len(herdr.prompts) == 5 and "hi" in herdr.prompts[-1][1]


def test_tick_refresh_prevents_idle_exit(scenario):
    team, rt, herdr, store, path, _ = scenario
    team.idle_exit_min = 1
    team.state["a"]["state_since"] = NOW - 120
    transcript(path, 140_000)
    acts, _ = rt.tick()
    assert not any(act[:2] == ("stop", "a") for act in acts)
    assert [text for _, text in herdr.prompts] == [COMPACT[0]]
    assert [store.get(mid)["body"] for mid in team.state["a"]["refresh_mids"]] == COMPACT


def test_tick_refresh_waits_for_background_task(scenario):
    team, rt, _, store, path, clock = scenario
    transcript(path, 140_000, background=True)
    rt.tick()
    assert store.pending("a", held=True) == []
    clock[0] += 1
    append_record(path, {"type": "user", "timestamp": stamp(clock[0]), "message": {"content":
        "<task-notification><tool-use-id>toolu_bg</tool-use-id></task-notification>"}})
    rt.tick()
    assert [store.get(mid)["body"] for mid in team.state["a"]["refresh_mids"]] == COMPACT


@pytest.mark.parametrize("guard", [pytest.param("held", id="held"), pytest.param("skip", id="refresh-skip")])
def test_tick_refresh_respects_hold_and_skip(scenario, guard):
    team, rt, _, store, path, _ = scenario
    transcript(path, 140_000)
    if guard == "held":
        team.held = lambda key: key == "a"
    else:
        team.cfg["refresh_skip"] = ["a"]
    rt.tick()
    assert store.pending("a", held=True) == []


@pytest.mark.parametrize("in_progress", [pytest.param(True, id="refresh-in-progress"),
                                        pytest.param(False, id="no-refresh")])
def test_compact_now_respects_refresh(scenario, in_progress):
    team, rt, _, store, path, _ = scenario
    if in_progress:
        transcript(path, 160_000, age=51 * 60)
        rt.tick()
        assert [store.get(mid)["body"] for mid in team.state["a"]["refresh_mids"]] == COMPACT
    before = [r["body"] for r in store.pending("a", held=True) if r["kind"] == RUNTIME]
    lines = []
    rt.log = lines.append
    cli.cmd_compact_now(team, rt, SimpleNamespace(name="a"))
    assert len(lines) == 1 and team.session("a").display in lines[0]
    after = [r["body"] for r in store.pending("a", held=True) if r["kind"] == RUNTIME]
    assert after == (before if in_progress else [COMPACT[2],
        "Compaction done. Do steps 1-3 of .claude/commands/recover-from-compact.md (find your handoff, walk "
        "back if needed, check the repo), then carry on with the work in progress."])
