import json
import os
from pathlib import Path
import shlex
import signal
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[3]
FAKE = ROOT / "tests/runtime/claude-fake"
BOGUS = "Mon Jan  1 00:00:00 2001"


@pytest.mark.parametrize("live", [True, False], ids=["live", "gone"])
def test_v55_proc_start(runtime_codeteam, v55_owner_child, v55_token, live):
    child = v55_owner_child
    expected = v55_token(child.pid) if live else None
    if not live:
        child.terminate()
        child.wait()
    assert runtime_codeteam._rt().proc_start(child.pid) == expected


@pytest.mark.parametrize("birth,expected", [("match", True), ("differs", False), ("missing", False)])
def test_v55_owner_matches(runtime_codeteam, v55_owner_child, v55_token, birth, expected):
    entry = {"pid": v55_owner_child.pid}
    if birth != "missing":
        entry["birth"] = v55_token(entry["pid"]) if birth == "match" else BOGUS
    assert runtime_codeteam._rt().owner_matches(entry) is expected


@pytest.mark.parametrize("birth,killed", [("match", True), ("differs", False), ("missing", False)])
def test_v55_precise_kill(runtime_codeteam, v55_owner_child, v55_token, tmp_path, birth, killed):
    child = v55_owner_child
    entry = {"pid": child.pid, "cwd": str(tmp_path), "match": "sleep"}
    if birth != "missing":
        entry["birth"] = v55_token(child.pid) if birth == "match" else BOGUS
    result = runtime_codeteam._rt().precise_kill("runtime", entry)
    assert result is killed
    if killed:
        child.wait(timeout=5)
        assert child.returncode is not None
    else:
        assert child.poll() is None
        assert f"unknown owner: {child.pid}" in entry["kill_refused"]


def test_v55_register(v55_owner_child, v55_token, tmp_path):
    registry = tmp_path / "registry.json"
    subprocess.run([
        sys.executable, str(ROOT / "bin/codeteam-rt"), "--registry", str(registry),
        "register", "runtime", "--pid", str(v55_owner_child.pid), "--cwd", str(tmp_path),
        "--mail", str(tmp_path / "mail"), "--target", "target", "--launch", "launch",
    ], check=True, capture_output=True, text=True)
    assert json.loads(registry.read_text())["sessions"]["runtime"]["birth"] == v55_token(v55_owner_child.pid)


def test_v55_cmd_procreg(runtime_codeteam, v55_zone_team, v55_token, monkeypatch, tmp_path):
    t = v55_zone_team.team
    t.home.mkdir(parents=True, exist_ok=True)
    t.team_file.write_text(json.dumps({"lanes": {"runtime": {"path": "runtime"}}}))
    runtime_codeteam._rt()
    monkeypatch.setenv("PATH", "/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin")
    process = subprocess.Popen([sys.executable, str(FAKE), "runtime", str(tmp_path / "transcript")],
                               stdin=subprocess.PIPE, cwd=tmp_path)
    try:
        runtime_codeteam.cmd_procreg(t, SimpleNamespace(parent=os.getpid(), name="runtime"))
        entry = json.loads(runtime_codeteam.registry_file(t).read_text())["runtime"]
        assert entry["pid"] == process.pid
        assert entry["birth"] == v55_token(process.pid)
    finally:
        if process.poll() is None:
            process.terminate()
        process.wait()
        process.stdin.close()


@pytest.mark.parametrize("live", [True, False], ids=["child", "no-child"])
def test_v55_settle_launching(runtime_codeteam, v55_zone_team, v55_token, monkeypatch, tmp_path, live):
    t = v55_zone_team.team
    t.home.mkdir(parents=True, exist_ok=True)
    team = {"lanes": {"runtime": {"path": "runtime"}}}
    registry = runtime_codeteam.registry_file(t)
    registry.write_text(json.dumps({"runtime": {"state": "launching", "launching_since": time.time()}}))
    runtime_codeteam._rt()
    monkeypatch.setenv("PATH", "/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin")
    process = None
    try:
        if live:
            script = t.home / "launch/runtime.sh"
            script.parent.mkdir()
            script.write_text(shlex.join([sys.executable, str(FAKE), "runtime", str(tmp_path / "transcript")]) + "; true\n")
            process = subprocess.Popen(["/bin/sh", str(script)], stdin=subprocess.PIPE, start_new_session=True)
            deadline = time.monotonic() + 10
            while not (tmp_path / "runtime.typed").exists() and time.monotonic() < deadline:
                time.sleep(0.05)
            assert (tmp_path / "runtime.typed").exists()
            pid = int(subprocess.run(["/usr/bin/pgrep", "-P", str(process.pid)],
                                     check=True, capture_output=True, text=True).stdout.strip())
            birth = v55_token(pid)
        runtime_codeteam.settle_launching(t, team)
        entry = json.loads(registry.read_text())["runtime"]
        if live:
            assert (entry["state"], entry["pid"], entry["birth"]) == ("awake", pid, birth)
        else:
            assert entry["state"] == "launching"
            assert "pid" not in entry
    finally:
        if process is not None:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
            process.wait()
            process.stdin.close()


@pytest.mark.parametrize("v55_owner_pane,case", [
    ("direct", "match"), ("parent", "descendant"), ("direct", "unicode-name"), ("direct", "unrelated"),
    ("direct", "differs"), ("direct", "missing"), ("direct", "terminal"), ("direct", "probe"),
], indirect=["v55_owner_pane"])
def test_v55_swap_out(runtime_codeteam, v55_zone_team, v55_owner_pane, v55_owner_child, v55_token, v55_typed_lines,
                      case, capsys, monkeypatch):
    t, team, pane_pid, typed = v55_owner_pane
    pid = v55_owner_child.pid if case == "unrelated" else pane_pid
    if case == "descendant":
        pid = int(subprocess.run(["/usr/bin/pgrep", "-P", str(pane_pid)], check=True,
                                 capture_output=True, text=True).stdout.strip())
    entry = {"state": "awake", "pid": pid, "launched_at": 1}
    if case != "missing":
        entry["birth"] = BOGUS if case == "differs" else v55_token(pid)
    registry = runtime_codeteam.registry_file(t)
    registry.write_text(json.dumps({"runtime": entry}))
    if case == "terminal":
        result = runtime_codeteam.tmux("rename-window", "-t", "=owner:0", "other")
        assert result.returncode == 0, result.stderr
    if case == "unicode-name":
        result = runtime_codeteam.tmux("new-window", "-d", "-t", "=owner:", "-n", "other window",
                                       "/bin/sleep", "300")
        assert result.returncode == 0, result.stderr
    with monkeypatch.context() as patch:
        if case == "probe":
            patch.setattr(runtime_codeteam, "TMUX", "/usr/bin/false")
        result = runtime_codeteam.swap_out(t, team, "runtime", time.time())
    if case in ("match", "descendant", "unicode-name"):
        assert result is True
        assert "/exit" in v55_typed_lines(typed, "/exit")
        if case == "unicode-name":
            assert "owner probe failed" not in capsys.readouterr().out
    elif case == "probe":
        assert result is False
        time.sleep(0.5)
        assert typed.read_text() == ""
        output = capsys.readouterr().out
        assert "owner probe failed" in output
        assert "unknown owner" not in output
    else:
        assert result is False
        time.sleep(0.5)
        assert typed.read_text() == ""
        assert f"unknown owner: {pid}" in capsys.readouterr().out
        assert f"unknown owner: {pid}" in json.loads(registry.read_text())["runtime"].get("unknown_owner", "")
        if case == "terminal":
            assert not v55_zone_team.programs.exists() or "osascript" not in v55_zone_team.programs.read_text()


def test_v55_swap_out_no_server(runtime_codeteam, v55_no_tmux, v55_zone_team, v55_owner_child, v55_token, capsys):
    t, team = v55_no_tmux
    pid = v55_owner_child.pid
    registry = runtime_codeteam.registry_file(t)
    registry.write_text(json.dumps({"runtime": {"state": "awake", "pid": pid, "birth": v55_token(pid), "launched_at": 1}}))
    assert runtime_codeteam.swap_out(t, team, "runtime", time.time()) is False
    output = capsys.readouterr().out
    assert "owner probe failed" not in output
    assert f"unknown owner: {pid}" in output
    assert f"unknown owner: {pid}" in json.loads(registry.read_text())["runtime"].get("unknown_owner", "")
    assert not v55_zone_team.programs.exists() or "osascript" not in v55_zone_team.programs.read_text()


@pytest.mark.parametrize("action,birth", [
    ("exit", "match"), ("exit", "differs"), ("exit", "missing"),
    ("compact", "match"), ("compact", "differs"), ("compact", "missing"),
])
def test_v55_cmd_tick(runtime_codeteam, v55_owner_pane, v55_token, v55_typed_lines, monkeypatch, action, birth, capsys):
    t, _, pid, typed = v55_owner_pane
    monkeypatch.setattr(runtime_codeteam, "EXIT_AFTER_H", 1 if action == "exit" else 1000000)
    monkeypatch.setattr(runtime_codeteam, "COMPACT_AFTER_H", 1)
    entry = {"state": "awake", "pid": pid, "launched_at": time.time() - 7200}
    if birth != "missing":
        entry["birth"] = v55_token(pid) if birth == "match" else BOGUS
    registry = runtime_codeteam.registry_file(t)
    registry.write_text(json.dumps({"runtime": entry}))
    runtime_codeteam.cmd_tick(t, SimpleNamespace())
    output = capsys.readouterr().out
    if birth == "match" or (action == "compact" and birth == "missing"):
        assert f"/{action}" in v55_typed_lines(typed, f"/{action}")
        if birth == "missing":
            assert "runtime: no recorded identity" in output
    else:
        time.sleep(0.5)
        assert typed.read_text() == ""
        assert f"unknown owner: {pid}" in output
        assert f"unknown owner: {pid}" in json.loads(registry.read_text())["runtime"].get("unknown_owner", "")


@pytest.mark.parametrize("birth", ["match", "differs"])
def test_v55_cmd_compact_now(runtime_codeteam, v55_owner_pane, v55_token, v55_typed_lines, tmp_path, birth, capsys):
    t, _, pid, typed = v55_owner_pane
    registry = runtime_codeteam.registry_file(t)
    registry.write_text(json.dumps({"runtime": {"state": "awake", "pid": pid,
                                                "birth": v55_token(pid) if birth == "match" else BOGUS}}))
    runtime_codeteam.cmd_compact_now(t, SimpleNamespace(session="runtime", transcript=str(tmp_path / "transcript")))
    output = capsys.readouterr().out
    if birth == "match":
        lines = v55_typed_lines(typed, "Compaction done.")
        assert "/compact" in lines
        assert any(line.startswith("Compaction done.") for line in lines)
        assert "resumed after /compact" in output
    else:
        time.sleep(0.5)
        assert typed.read_text() == ""
        assert "could not type" in output
        assert f"unknown owner: {pid}" in output
        assert f"unknown owner: {pid}" in json.loads(registry.read_text())["runtime"]["unknown_owner"]


def test_v55_resume_api_stalled_no_server(runtime_codeteam, v55_no_tmux, v55_zone_team, v55_owner_child,
                                          tmp_path, capsys):
    t, team = v55_no_tmux
    transcript = tmp_path / "api.jsonl"
    transcript.write_text(json.dumps({"type": "assistant", "isApiErrorMessage": True,
                                      "timestamp": "2001-01-01T00:00:00Z", "error": "overloaded"}) + "\n")
    entry = {"state": "awake", "pid": v55_owner_child.pid, "transcript": str(transcript)}
    runtime_codeteam.registry_file(t).write_text(json.dumps({"runtime": entry}))
    runtime_codeteam.resume_api_stalled(t, team, {"runtime": entry})
    output = capsys.readouterr().out
    assert "owner probe failed" not in output
    assert "runtime: no recorded identity" in output
    assert any('do script "codeteam: your last request was refused by the API (' in call
               for call in v55_zone_team.programs.read_text().split("osascript -e ")[1:])


@pytest.mark.parametrize("birth", ["match", "differs", "missing"])
def test_v55_resume_api_stalled(runtime_codeteam, v55_owner_pane, v55_token, v55_typed_lines, tmp_path, birth, capsys):
    t, team, pid, typed = v55_owner_pane
    transcript = tmp_path / "api.jsonl"
    transcript.write_text(json.dumps({"type": "assistant", "isApiErrorMessage": True,
                                      "timestamp": "2001-01-01T00:00:00Z", "error": "overloaded"}) + "\n")
    entry = {"state": "awake", "pid": pid, "transcript": str(transcript)}
    if birth != "missing":
        entry["birth"] = v55_token(pid) if birth == "match" else BOGUS
    registry = runtime_codeteam.registry_file(t)
    registry.write_text(json.dumps({"runtime": entry}))
    runtime_codeteam.resume_api_stalled(t, team, {"runtime": entry})
    output = capsys.readouterr().out
    if birth == "differs":
        time.sleep(0.5)
        assert typed.read_text() == ""
        assert f"unknown owner: {pid}" in output
        assert f"unknown owner: {pid}" in json.loads(registry.read_text())["runtime"].get("unknown_owner", "")
    else:
        prefix = "codeteam: your last request was refused by the API"
        assert any(line.startswith(prefix) for line in v55_typed_lines(typed, prefix))
        if birth == "missing":
            assert "runtime: no recorded identity" in output
