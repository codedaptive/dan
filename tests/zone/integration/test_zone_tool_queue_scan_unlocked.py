# codechi:test zit
"""Interleave another client with a scan after the directory listing and before the claim."""
import json

import pytest
from dan.model.process import Result
from dan.zone.claim_fallback import claim_fallback
from dan.zone.enqueue import enqueue


@pytest.mark.parametrize("operation,rival", [
    ("enqueue", False),
    ("claim_fallback", False),
    ("claim_fallback", True),
])
def test_queue_scan_does_not_hold_lock(zone_ports, monkeypatch, operation, rival):
    p = zone_ports
    q = p.queue
    p.files.ensure_folder(q)
    p.proc.programs["client"] = lambda call: (600, Result(0))
    p.pid = p.proc.spawn_detached(["client"])
    record = p.cwd / "record"
    job = {"ticket": "queued", "kind": "run", "class": "dev", "state": "queued", "submitted": 1,
           "key": "slot python", "command": ["true"], "worktree": str(p.cwd),
           "test_flags": ["--salt", "same"], "record": str(record)}
    p.files.write_atomic(q / "queued.json", json.dumps(job))
    if operation == "claim_fallback" and not rival:
        running = dict(job, ticket="running", state="running", pid=p.pid)
        p.files.write_atomic(q / "running.json", json.dumps(running))
    hold = q / "zz-hold.json"
    p.files.write_atomic(hold, "{}")
    read = p.files.read_text
    probes = []

    def probe(path, **kwargs):
        if path == hold:
            token = p.files.lock(q / ".lock", timeout=0)
            probes.append(token is not None)
            if token is not None:
                p.files.unlock(token)
            if rival:
                p.files.remove(hold)
                p.files.write_atomic(q / "other.json", json.dumps(dict(job, ticket="other")))
                probes.append(claim_fallback(q, "other", "test", record, ports=p))
            return "{}"
        return read(path, **kwargs)

    monkeypatch.setattr(p.files, "read_text", probe)
    if operation == "enqueue":
        assert enqueue(q, dict(job, ticket="new"), True, ports=p) == ("queued", False)
        assert not p.files.exists(q / "new.json")
    else:
        assert claim_fallback(q, "queued", "test", record, ports=p) is None
        assert json.loads(read(q / "queued.json"))["state"] == "queued"
    assert probes == ([True, True] if rival else [True]), "lock unavailable or rival could not claim"


@pytest.mark.parametrize("age,fallback,claimed,state", [
    pytest.param(5, False, True, "running", id="reused-pid"),
    pytest.param(0, False, None, "queued", id="live-run"),
    pytest.param(5, True, None, "queued", id="live-fallback"),
])
def test_claim_fallback_running_pid_start(zone_ports, age, fallback, claimed, state):
    p = zone_ports
    q = p.queue
    p.files.ensure_folder(q)
    p.proc.programs["x"] = lambda call: (600, Result(0))
    pid = p.proc.spawn_detached(["x"])
    record = p.cwd / "record"
    job = {"ticket": "queued", "kind": "run", "class": "dev", "state": "queued", "submitted": 1,
           "key": "slot python", "command": ["true"], "worktree": str(p.cwd),
           "test_flags": ["--salt", "same"], "record": str(record)}
    p.files.write_atomic(q / "queued.json", json.dumps(job))
    p.files.write_atomic(q / "running.json", json.dumps(dict(job, ticket="running", state="running", pid=pid,
                                                            started=p.clock.now() - age, fallback=fallback)))
    assert claim_fallback(q, "queued", "test", record, ports=p) is claimed
    assert json.loads(p.files.read_text(q / "queued.json"))["state"] == state
