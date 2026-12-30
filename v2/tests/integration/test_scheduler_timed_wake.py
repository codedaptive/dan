# codechi:test zit
import json
import shlex
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.adapters.mailstore import SqliteMailStore
from dan.fakes.terminals import FakeTerminals
from dan.scheduler.runtime import Runtime
from dan.transcripts.turn_evidence import turn_evidence
from dan.testing import scheduler as loop
from dan.testing.scheduler_put_seat import put_seat

from loop_support import FakeHerdr, FakeStore, FakeTeam, Team, _jsonl, _record, make_inputs, make_runtime

T0 = 2_000_000_000.0
EXPECTED = {
    "sender": "codeteam",
    "kind": "REQUEST",
    "target": "Director",
    "channel": "Director",
    "body": "Timed check (every 30 min): do your full check.",
}


def timed_rows(store):
    return [row for row in store.after(0) if row["body"].startswith("Timed check")]


@pytest.fixture
def timed_wake_case(tmp_path, monkeypatch, request):
    now = [T0]
    monkeypatch.setattr(loop.clock, "now", lambda: now[0])
    monkeypatch.setattr(loop.clock, "monotonic", lambda: now[0])

    def build(assistants, external=False, absent=False, terminals=None):
        if external:
            team = Team(*make_inputs(tmp_path, assistants=assistants, env={"HOME": str(tmp_path)}))
        elif absent:
            manifest, settings, ports = make_inputs(tmp_path, assistants=assistants, env={"HOME": str(tmp_path)})
            team = Team(manifest, settings, replace(ports, clock=loop.clock))
        else:
            team = FakeTeam(tmp_path, ["Director"])
            team.data = SimpleNamespace(root=team.dir, manifest={}, assistants=assistants)
        team.gather_s, team.warm_s = 10**10, 0
        herdr = FakeHerdr({})
        store = SqliteMailStore(tmp_path / "timed-wake.db", files=team.ports.files, clock=loop.clock) if absent else FakeStore()
        if absent:
            request.addfinalizer(store.close)
        rt = make_runtime(team, log=lambda *_: None, herdr=herdr, store=store, terminals=terminals)
        if absent:
            rt = Runtime(team, replace(rt.ports, files=team.ports.files), log=lambda *_: None,
                         hc_core=rt.hc_core, codex_screen=rt.codex_screen, turn_evidence=turn_evidence)
        if not external and not absent:
            rt.terminals.report(put_seat(rt, team.session("Director"), "Director"), "idle")
        return SimpleNamespace(clock=now, team=team, store=store, herdr=herdr, rt=rt)

    return build


@pytest.mark.parametrize("case", [
    pytest.param("period", id="one-per-period"),
    pytest.param("restart", id="restart-keeps-period"),
    pytest.param("waiting", id="never-two-waiting"),
    pytest.param("halted", id="halted-method"),
    pytest.param("down", id="down-file"),
    pytest.param("held", id="held-seat"),
    pytest.param("unset", id="no-period"),
    pytest.param("external", id="external-not-woken"),
    pytest.param("start", id="start-holds-wake-until-recovery"),
    pytest.param("deliver", id="deliver-sends-due-wake"),
    pytest.param("settle", id="settle-held-wake"),
])
def test_runtime_tick_timed_wake(timed_wake_case, case):
    assistants = {"Director": {"name": "Director", "timed_wake_min": 30}}
    if case == "start":
        assistants["Director"]["agent"] = "director"
    if case == "unset":
        assistants = {"Director": {"name": "Director"}}
    if case == "external":
        assistants = {"Backporter": {"external": True, "timed_wake_min": 30}}
    inputs = []

    def on_input(address, text):
        inputs.append((address, text))
        terminals.report(address, "working")

    terminals = FakeTerminals(on_input=on_input) if case in ("deliver", "start") else None
    scenario = timed_wake_case(assistants, external=case == "external", absent=case == "start",
                               terminals=terminals)
    clock, team, store, rt = scenario.clock, scenario.team, scenario.store, scenario.rt

    if case == "deliver":
        team.gather_s = 0
        team.load_state()["Director"]["first_turn_seen"] = True
    if case == "halted":
        team.halted = lambda: True
    if case == "down":
        loop.write(team.dir / "down", "")
    if case == "held":
        team.holds = {"Director"}

    rt.tick()
    assert len(timed_rows(store)) == 0
    clock[0] = T0 + 30 * 60
    rt.tick()
    if case == "period":
        assert len(timed_rows(store)) == 1
        assert {key: timed_rows(store)[0][key] for key in EXPECTED} == EXPECTED
        store.mark(timed_rows(store)[0]["id"], "delivered")
        clock[0] = T0 + 45 * 60
        rt.tick()
        assert len(timed_rows(store)) == 1
        clock[0] = T0 + 60 * 60
        rt.tick()
        assert len(timed_rows(store)) == 2
        return
    if case == "restart":
        assert len(timed_rows(store)) == 1
        store.mark(timed_rows(store)[0]["id"], "delivered")
        fresh = make_runtime(team, log=lambda *_: None, herdr=scenario.herdr, store=store,
                             terminals=rt.terminals)
        clock[0] = T0 + 40 * 60
        fresh.tick()
        assert len(timed_rows(store)) == 1
        clock[0] = T0 + 60 * 60
        fresh.tick()
        assert len(timed_rows(store)) == 2
        return
    if case == "deliver":
        assert len(timed_rows(store)) == 1
        first_id = timed_rows(store)[0]["id"]
        assert store.get(first_id)["state"] == "queued"
        clock[0] = T0 + 3600
        rt.tick()
        assert store.get(first_id)["state"] == "delivered"
        assert any(f"#{first_id} REQUEST" in text for _, text in inputs)
        assert len(timed_rows(store)) == 1
        assert team.load_state()["Director"]["timed_wake_at"] == T0 + 3600
        return
    if case == "settle":
        assert len(timed_rows(store)) == 1
        first_id = timed_rows(store)[0]["id"]
        store.mark(first_id, "held", "agent_blocked")
        rec = team.load_state()["Director"]
        rec["no_turn"] = {"seq": rec.get("seq"), "prompt": None, "since": T0 + 1800}
        path = team.dir / "s-director.jsonl"
        rec.update(sid="s-director", transcript=str(path))
        _jsonl(path, [_record("user", "2033-05-18T04:23:20Z",
                             f"[codeteam] #{first_id} REQUEST from codeteam to Coord-Director:\n"
                             "Timed check (every 30 min): do your full check.")])
        clock[0] = T0 + 3600
        rt.tick()
        assert store.get(first_id)["state"] == "delivered"
        assert len(timed_rows(store)) == 1
        assert team.load_state()["Director"]["timed_wake_at"] == T0 + 3600
        return
    if case == "start":
        assert len(timed_rows(store)) == 1
        first_id = timed_rows(store)[0]["id"]
        assert store.get(first_id)["state"] == "queued"
        assert team.load_state()["Director"]["timed_wake_at"] == T0 + 1800
        clock[0] = T0 + 3600
        rt.tick()
        rec = team.load_state()["Director"]
        address = rec["address"]
        script = team.ports.files.read_text(team.dir / "launch" / "Director.sh")
        prompt = shlex.split(script[script.index("\nexec ") + 1:])[-1]
        assert prompt.endswith(f'[delivery {rec["delivery_id"]}]')
        assert f"#{first_id} REQUEST" not in prompt
        assert EXPECTED["body"] not in prompt
        assert f"#{first_id} REQUEST" not in script
        assert EXPECTED["body"] not in script
        assert rec["recovery_pending"] is True
        assert store.get(first_id)["state"] == "queued"
        assert rec["timed_wake_at"] == T0 + 1800
        assert rec["timed_wake_mid"] == first_id

        home = Path(rec["session_dir"])
        transcript = home / f'{rec["sid"]}.jsonl'
        team.ports.files.ensure_folder(home)
        team.ports.files.write_text(transcript, "")
        team.ports.files.write_text(home / ".session.json", json.dumps({
            "team": Path(team.manifest).stem, "seat": "Director", "start_id": rec["start_id"],
            "session_id": rec["sid"], "source": "startup", "transcript_path": str(transcript),
        }))
        team.gather_s = 0
        terminals.report(address, "idle")
        clock[0] = T0 + 3601
        rt.tick()
        clock[0] = T0 + 3640
        _, status = rt.tick()
        assert status["Director"] == "idle"
        rec = team.load_state()["Director"]
        assert rec["recovery_pending"] is True
        assert store.get(first_id)["state"] == "queued"
        assert rec["timed_wake_at"] == T0 + 1800
        assert rec["timed_wake_mid"] == first_id
        assert len(timed_rows(store)) == 1
        assert inputs == []

        records = [
            _record("user", loop.utc_stamp(T0 + 3640), prompt),
            {"type": "system", "subtype": "turn_duration", "timestamp": loop.utc_stamp(T0 + 3641)},
        ]
        team.ports.files.write_text(transcript, "".join(json.dumps(row) + "\n" for row in records))
        clock[0] = T0 + 3642
        rt.tick()
        rec = team.load_state()["Director"]
        assert rec["recovery_pending"] is False
        assert store.get(first_id)["state"] == "delivered"
        assert len(inputs) == 1
        assert inputs[0][0] == address
        assert f"#{first_id} REQUEST" in inputs[0][1]
        assert EXPECTED["body"] in inputs[0][1]
        assert len(timed_rows(store)) == 1
        assert rec["timed_wake_at"] == T0 + 3642
        assert rec["timed_wake_mid"] == first_id
        clock[0] = T0 + 3643
        rt.tick()
        assert len(inputs) == 1
        assert len(timed_rows(store)) == 1
        assert store.get(first_id)["state"] == "delivered"
        assert team.load_state()["Director"]["timed_wake_at"] == T0 + 3642
        return
    if case == "waiting":
        assert len(timed_rows(store)) == 1
        for minutes in (60, 90):
            clock[0] = T0 + minutes * 60
            rt.tick()
            assert len(timed_rows(store)) == 1
        return
    assert len(timed_rows(store)) == 0
    clock[0] = T0 + 60 * 60
    rt.tick()
    assert len(timed_rows(store)) == 0
    if case == "external":
        assert "fixture-backporter" not in [term.name for term in rt.terminals.list()]
        assert not any("fixture-backporter" in str(event) for event in scenario.herdr.prompts)
