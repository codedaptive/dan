# codechi:test zit
"""Stale queue records, reused process IDs, and concurrent removal."""
import json
import signal
from pathlib import Path

import pytest
from dan.buildq.slot.admission import same_build_running, write_job
from dan.buildq.watchdog.sweep_queue import sweep_queue
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.testing.buildq import child, job, process_listing


@pytest.mark.parametrize("marked, unstamped", [
    pytest.param(False, False, id="ordinary-jobs"),
    pytest.param(True, False, id="always-orphan-and-duplicate"),
    pytest.param(False, True, id="unstamped-queued-and-duplicate"),
])
def test_sweep_duplicates_and_orphans(ports, tmp_path, monkeypatch, marked, unstamped):
    files, proc = ports.files, ports.proc
    process_listing(proc)
    now = ports.clock.now()
    dead = child(proc, 0)
    old, new, other, reused1, reused2, wrong = [child(proc, 0, 60) for _ in range(6)]
    for number, (pid, state, kind, offset, tool, command, tree) in enumerate([
        (dead, "queued", "slot", 0, "test-child", "check", "a"),
        (old, "running", "slot", 1, "test-child", "check", "a"),
        (new, "running", "slot", 2, "test-child", "check", "a"),
        (other, "running", "slot", 3, "test-child", "test", "a"),
        (dead, "queued", "run", 0, "test-child", "check", "a"),
        (reused1, "running", "slot", -2, "test-child", "check", "b"),
        (reused2, "running", "slot", -1, "test-child", "check", "b"),
        (wrong, "running", "slot", .5, "cargo", "check", "a"),
    ], 1):
        ticket = str(number)
        row = job(ticket, state=state, kind=kind, pid=pid, tool=tool, submitted=now + offset,
                  command=["cargo", command], worktree=tree)
        if marked and ticket in ("1", "2"):
            row["always"] = True
        if unstamped and ticket in ("1", "2"):
            row["submitted"] = None
        if unstamped and ticket == "1":
            row["pid"] = child(proc, 0, 60)
        files.write_atomic(tmp_path / f"{ticket}.json", json.dumps(row))

    def cancel(call):
        _, category, verb, ticket = call.argv
        assert (category, verb) == ("job", "cancel")
        path = Path(call.env[env_name("CODETEAM_QUEUE_DIR")]) / f"{ticket}.json"
        row = json.loads(files.read_text(path))
        if row["state"] != "queued":
            return 0, Result(1)
        files.write_atomic(path, json.dumps(dict(row, state="broken")))
        return 0, Result(0, b"cancelled")

    proc.programs[str(ports.root / "bin/zone-tool")] = cancel
    gone = tmp_path / "0-hhhhhh.json"
    files.symlink(gone, tmp_path / "pruned.json")
    listed = files.glob(tmp_path, "*.json")
    assert listed[0] == gone and len(listed) == 9
    lines = sweep_queue(ports, tmp_path)
    assert json.loads(files.read_text(tmp_path / "1.json"))["state"] == ("queued" if marked else "broken")
    if marked or unstamped:
        assert proc.pid_alive(old)
    else:
        assert proc.wait(old) == -signal.SIGTERM
    if unstamped:
        assert not any(line.startswith("stopped 2:") for line in lines)
        assert "cancelled 1: queued cargo check whose process is not verified alive (a)" in lines
    elif not marked:
        assert "cancelled 1: queued cargo check whose process is gone (a)" in lines
    assert all(proc.pid_alive(pid) for pid in (new, other, reused1, reused2, wrong))
    assert json.loads(files.read_text(tmp_path / "5.json"))["state"] == "queued"
    assert not any("hhhhhh" in line for line in lines)


@pytest.mark.parametrize("always, marked", [
    pytest.param(True, True, id="always-true"),
    pytest.param("true", False, id="always-string-true"),
    pytest.param(1, False, id="always-one"),
])
def test_minimal_always_job(ports, tmp_path, always, marked):
    files, proc = ports.files, ports.proc
    ports.git.init(str(ports.cwd))
    process_listing(proc)
    old = child(proc, 0, 60)
    new = child(proc, 0, 60)
    now = ports.clock.now()
    row = {"ticket": "old", "kind": "slot", "class": "dev", "key": "slot cargo", "tool": "test-child",
           "state": "queued", "worktree": str(ports.cwd), "cwd": str(ports.cwd), "command": ["cargo", "build"],
           "pid": old, "submitted": now, "always": always}

    queued = tmp_path / "queued"
    files.ensure_folder(queued)
    queued_job = queued / "old.json"
    files.write_atomic(queued_job, json.dumps(row))
    returned, own = write_job(ports, queued, "cargo", ["build"])
    unchanged = json.loads(files.read_text(queued_job))

    running = tmp_path / "running"
    files.ensure_folder(running)
    row["state"] = "running"
    files.write_atomic(running / "old.json", json.dumps(row))
    found = same_build_running(ports, running, "cargo", ["build"])

    duplicates = tmp_path / "duplicates"
    files.ensure_folder(duplicates)
    older_job = duplicates / "old.json"
    files.write_atomic(older_job, json.dumps(row))
    files.write_atomic(duplicates / "new.json", json.dumps(job(
        "new", kind="slot", state="running", pid=new, tool="test-child", submitted=now + 1,
        worktree=str(ports.cwd), command=["cargo", "build"])))
    sweep_queue(ports, duplicates)

    assert unchanged == {**row, "state": "queued"}
    assert files.exists(returned)
    assert own is marked
    assert ((returned != queued_job), found, proc.pid_alive(old),
            json.loads(files.read_text(older_job))["state"]) == (
                marked, None if marked else row, marked, "running")
    assert proc.pid_alive(new)


@pytest.mark.parametrize(
    "command,cwds,fingerprints,stopped,tokens",
    [
        pytest.param(["cctao", "check"], ("/tree/a", "/tree/a"), ("hash-a", "hash-a"),
                     True, ("old", "new", "cctao check", "/tree"), id="cctao-twins"),
        pytest.param(["cctao", "check"], ("/tree/a", "/tree/b"), ("hash-a", "hash-a"),
                     False, (), id="cctao-other-cwd"),
        pytest.param(["cctao", "check"], ("/tree/a", "/tree/a"), ("hash-a", "hash-b"),
                     False, (), id="cctao-other-fingerprint"),
        pytest.param(["cctao", "check"], ("/tree/a", "/tree/a"), (None, None),
                     False, (), id="cctao-no-fingerprint"),
        pytest.param(["cargo", "check"], ("/tree/a", "/tree/b"), (None, None),
                     True, ("old", "new", "cargo check", "/tree"), id="cargo-other-cwd"),
    ],
)
def test_sweep_running_duplicates_by_tool(ports, tmp_path, command, cwds, fingerprints, stopped, tokens):
    files, proc = ports.files, ports.proc
    process_listing(proc)
    proc.programs[command[0]] = lambda call: (60, Result(0))
    old, new = [proc.start_job(command, stream=False) for _ in range(2)]
    for ticket, pid, submitted, cwd, fingerprint in zip(
        ("old", "new"), (old, new), (ports.clock.now(), ports.clock.now() + 1), cwds, fingerprints
    ):
        row = job(ticket, state="running", kind="slot", pid=pid, tool=command[0], submitted=submitted,
                  command=command, worktree="/tree", cwd=cwd, fingerprint=fingerprint)
        files.write_atomic(tmp_path / f"{ticket}.json", json.dumps(row))
    assert proc.pid_alive(old) and proc.pid_alive(new)

    lines = sweep_queue(ports, tmp_path)

    if stopped:
        assert proc.wait(old) == -signal.SIGTERM
        assert proc.pid_alive(new)
        assert len(lines) == 1
        assert all(token in lines[0] for token in tokens)
    else:
        assert proc.pid_alive(old) and proc.pid_alive(new)
        assert lines == []
