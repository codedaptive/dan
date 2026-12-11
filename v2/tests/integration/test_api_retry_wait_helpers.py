"""Quiet helper recovery through the real loop tick."""
import datetime as dt
import json
import os
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from conftest import DiskTeam, FakeHerdr, integration_module, real_store
from codeteam2 import scheduler
from codeteam2.scheduler import Runtime

pytestmark = integration_module
START = 1_000_000.0


@pytest.fixture
def setup(tmp_path, monkeypatch):
    now = [START]
    monkeypatch.setattr(scheduler, "ts", lambda: now[0])
    with real_store() as store:
        team = DiskTeam(tmp_path, ["orc", "a"])
        team.t.home = team.dir
        team.render_roles = lambda: None
        team.gather_s = 10**12
        herdr = FakeHerdr({"orc": "idle", "a": "working"})
        logs = []
        paths = {key: tmp_path / f"sid-{key}.jsonl" for key in ("orc", "a")}
        state = {}
        for key, path in paths.items():
            path.write_text('{}\n')
            herdr.births[key] = START - 10000
            state[key] = {"sid": f"sid-{key}", "transcript": str(path), "starting_at": START - 10000,
                          "status": herdr.status[key], "identity": herdr.agent_identity(key)}
        team.save_state(state)
        herdr.screen = "Claude Code\nworking"
        rt = Runtime(team, log=logs.append, herdr=herdr, store=store)
        yield SimpleNamespace(team=team, herdr=herdr, store=store, rt=rt, logs=logs, paths=paths, now=now)


@pytest.mark.parametrize("case", ["record-path-not-directory", "helper-vanished"])
def test_tick_survives_oserror(setup, tmp_path, monkeypatch, case):
    s = setup
    monkeypatch.setenv("CODETEAM_MODEL_TURNS", str(tmp_path / "turns.json"))
    if case == "record-path-not-directory":
        parent = tmp_path / "not-a-directory"
        parent.write_text("file")
        monkeypatch.setenv("CODETEAM_MODEL_TURNS", str(parent / "turns.json"))
        stamp = dt.datetime.fromtimestamp(START, dt.timezone.utc).isoformat()
        s.paths["a"].write_text(json.dumps({"type": "assistant", "timestamp": stamp,
            "message": {"model": "claude-opus-5-5", "content": [{"type": "text", "text": "done"}]}}) + "\n")
        s.herdr.status["a"] = "idle"
    else:
        folder = tmp_path / "sid-a" / "subagents"
        folder.mkdir(parents=True)
        vanished = folder / "agent-gone.jsonl"
        vanished.write_text('{}\n')
        stat = Path.stat
        def stat_after_glob(path, *args, **kwargs):
            if path == vanished:
                raise FileNotFoundError("helper vanished")
            return stat(path, *args, **kwargs)
        monkeypatch.setattr(Path, "stat", stat_after_glob)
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
    folder.mkdir(parents=True)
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
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))
        meta = {"description": description, "finished": finished}
        if parent:
            meta["parentAgentId"] = parent
        (folder / f"agent-{ident}.meta.json").write_text(json.dumps(meta))
        os.utime(path, (when,) * 2)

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
            s.paths["a"].write_text(json.dumps(stop) + "\n")
        if case == "restart-named":
            s.paths["a"].write_text(json.dumps({"type": "user", "timestamp": stamp,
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
