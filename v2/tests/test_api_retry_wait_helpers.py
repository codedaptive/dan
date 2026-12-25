# codechi:test rit
"""Quiet helper recovery through the real loop tick."""
import datetime as dt
import json
import time
from types import SimpleNamespace

import pytest
from dan.fakes.terminals import FakeTerminals
from dan.seat.seat_labels import seat_labels
from dan.testing import scheduler as loop

from loop_support import DiskTeam, FakeHerdr, make_runtime, seat_run

START = 1_000_000.0


@pytest.fixture
def setup(tmp_path, monkeypatch):
    now = [START]
    monkeypatch.setattr(loop.clock, "now", lambda: now[0])
    store = loop.FakeStore()
    team = DiskTeam(tmp_path, ["orc", "a"])
    team.t.home = team.dir
    team.render_roles = lambda: None
    team.gather_s = 10**12
    herdr = FakeHerdr({"orc": "idle", "a": "working"})
    logs = []
    paths = {key: tmp_path / f"sid-{key}.jsonl" for key in ("orc", "a")}
    terminals = FakeTerminals()
    addresses, state = {}, {}
    for key, path in paths.items():
        loop.write(path, '{}\n')
        herdr.births[key] = START - 10000
        address = addresses[key] = terminals.run(
            key, str(tmp_path), ["claude"], labels=seat_labels(team.product, team.session(key).display)).address
        terminals.report(address, herdr.status[key])
        terminals.write(address, "Claude Code\nworking")
        state[key] = {"sid": f"sid-{key}", "transcript": str(path), "starting_at": START - 10000,
                      "status": herdr.status[key], "identity": herdr.agent_identity(key), **seat_run(address),
                      "turn": 0}
    team.save_state(state)
    herdr.screen = "Claude Code\nworking"
    rt = make_runtime(team, log=logs.append, herdr=herdr, store=store, terminals=terminals)
    yield SimpleNamespace(team=team, store=store, rt=rt, logs=logs, paths=paths, now=now, addresses=addresses)


@pytest.mark.parametrize("case", ["record-path-not-directory", "helper-vanished"])
def test_tick_survives_oserror(setup, tmp_path, monkeypatch, case):
    s = setup
    loop.model_turns = tmp_path / "turns.json"
    if case == "record-path-not-directory":
        parent = tmp_path / "not-a-directory"
        loop.write(parent, "file")
        loop.model_turns = parent / "turns.json"
        stamp = dt.datetime.fromtimestamp(START, dt.timezone.utc).isoformat()
        loop.write(s.paths["a"], json.dumps({"type": "assistant", "timestamp": stamp,
            "message": {"model": "claude-opus-5-5", "content": [{"type": "text", "text": "done"}]}}) + "\n")
        s.rt.terminals.report(s.addresses["a"], "idle")
    else:
        folder = tmp_path / "sid-a" / "subagents"
        loop.files.ensure_folder(folder)
        vanished = folder / "agent-gone.jsonl"
        loop.write(vanished, '{}\n')
        stat = loop.files.info
        def stat_after_glob(path, *args, **kwargs):
            if path == vanished:
                raise FileNotFoundError("helper vanished")
            return stat(path, *args, **kwargs)
        monkeypatch.setattr(loop.files, "info", stat_after_glob)
    try:
        s.rt.tick()
    except OSError as exc:
        pytest.fail(f"tick raised {type(exc).__name__}: {exc}")
    if case == "record-path-not-directory":
        assert any(("Coord-a" in line or "a:" in line) and "not-a-directory" in line for line in s.logs)
    else:
        assert s.store.pending("a") == []


@pytest.mark.parametrize("case", ["dead-together-once", "stopped", "restart-named", "blocked",
                                  "retry-wait", "quiet", "handed-back", "answered-closed"])
def test_quiet_helpers_tick(setup, case):
    s = setup
    folder = s.paths["a"].parent / "sid-a" / "subagents"
    loop.files.ensure_folder(folder)
    when = START - 7200
    stamp = dt.datetime.fromtimestamp(when, dt.timezone.utc).isoformat()
    prompt = {"type": "user", "timestamp": stamp, "message": {"content": "work"}}
    call = {"type": "assistant", "timestamp": stamp, "message": {"model": "claude-opus-5-5",
            "content": [{"type": "tool_use", "id": "toolu_1", "name": "Bash",
                         "input": {"command": "make zone-test-one"}}]}}
    answer = {"type": "assistant", "timestamp": stamp, "message": {"model": "claude-opus-5-5",
              "content": [{"type": "text", "text": "done"}]}}

    interrupt = {"type": "user", "timestamp": stamp,
                 "message": {"content": "[Request interrupted by user]"}}
    retry = {"type": "api-request", "timestamp": stamp, "params": {"model": "claude-opus-5-5"}}

    def write(ident, description, row, parent=None, finished=False):
        path = folder / f"agent-{ident}.jsonl"
        rows = row if isinstance(row, list) else [row]
        loop.write(path, "".join(json.dumps(r) + "\n" for r in rows))
        meta = {"description": description, "finished": finished}
        if parent:
            meta["parentAgentId"] = parent
        loop.write((folder / f"agent-{ident}.meta.json"), json.dumps(meta))
        loop.write(path, loop.files.read_bytes(path), mtime=when)

    if case == "dead-together-once":
        write("top42", "coordinate repair", call)
        write("child17", "inspect cache", interrupt, "top42")
        write("dead23", "repair index", interrupt)
    else:
        background = {"type": "user", "timestamp": stamp, "message": {"content": [
            {"type": "tool_result", "tool_use_id": "toolu_1", "content":
             "Command did not complete within its 180s timeout and was moved to the background (ID: bsapqti8h)"}]}}
        write("child17", "inspect cache", {"blocked": call, "handed-back": answer, "quiet": prompt,
              "retry-wait": retry, "stopped": prompt, "restart-named": interrupt,
              "answered-closed": [call, background, answer]}[case], finished=case == "answered-closed")
        if case == "stopped":
            stop = {"type": "assistant", "timestamp": stamp, "message": {"content": [
                {"type": "tool_use", "id": "stop1", "name": "TaskStop", "input": {"task_id": "child17"}}]}}
            loop.write(s.paths["a"], json.dumps(stop) + "\n")
        if case == "restart-named":
            loop.write(s.paths["a"], json.dumps({"type": "user", "timestamp": stamp,
                                               "message": {"content": "Recover child17"}}) + "\n")
    s.rt.tick()
    s.now[0] += 61
    s.rt.tick()
    s.now[0] += 301
    s.rt.tick()
    notes = [row["body"] for row in s.store.pending("a")]
    if case != "dead-together-once":
        assert notes == []
        return
    assert len(notes) == 1
    for token in ("child17 (inspect cache)", "dead23 (repair index)", "top42 (coordinate repair)",
                  str(folder), time.strftime("%H:%M", time.localtime(when)), "interrupt", "under"):
        assert token in notes[0]
    assert "stop" in notes[0].lower() and "start" in notes[0].lower()
    assert any("Coord-a" in line and "child17" in line and "dead23" in line for line in s.logs)
