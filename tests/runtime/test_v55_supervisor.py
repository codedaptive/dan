# codechi:test zit
"""Mail and tick decisions over the session's in-memory registry."""
import json
from types import SimpleNamespace

import pytest
from dan.model.process import Result
from dan.runtime.supervisor import Supervisor


@pytest.fixture
def supervisor(runtime_session):
    return Supervisor(runtime_session.ports)


def test_watch_waits_only_for_unanswered_mail(supervisor, tmp_path, shared_files, capsys):
    inbox = tmp_path / "inbox"
    shared_files.ensure_folder(tmp_path / "outbox")
    shared_files.write_text(tmp_path / "outbox/replied.md", "done")
    supervisor.cmd_send(SimpleNamespace(mail=tmp_path, name="replied", text="hello"))
    capsys.readouterr()
    args = SimpleNamespace(inbox=inbox, interval=3, timeout=5)
    start = shared_files.clock.now()
    assert supervisor.cmd_watch(args) == 0
    assert shared_files.clock.now() == start + 5
    assert capsys.readouterr().out == "timeout: no messages\n"
    supervisor.cmd_send(SimpleNamespace(mail=tmp_path, name="new.md", text="question\n\n"))
    assert shared_files.read_text(inbox / "new.md") == "question\n"
    capsys.readouterr()
    assert supervisor.cmd_watch(args) == 0
    assert capsys.readouterr().out == "messages: new.md\n"


@pytest.mark.parametrize("busy", [True, False])
def test_tick_requests_idle_reply_and_respects_busy(supervisor, shared_files, tmp_path, busy):
    args = SimpleNamespace(registry=tmp_path / "registry.json")
    proc = supervisor.ports.proc
    proc.programs["child"] = lambda req: (86400, Result(0))
    pid = proc.spawn_detached(["child"])
    entry = {"mail": str(tmp_path), "pid": pid, "state": "awake", "launched_at": shared_files.clock.now()}
    shared_files.write_text(args.registry, json.dumps({"sessions": {"lane": entry}}))
    shared_files.clock.sleep(supervisor.EXIT_AFTER + 1)
    supervisor.cmd_tick(args)
    pending = json.loads(shared_files.read_text(args.registry))["sessions"]["lane"]["pending_exit"]
    assert "Are you idle?" in shared_files.read_text(tmp_path / "inbox" / pending)
    if busy:
        shared_files.ensure_folder(tmp_path / "outbox")
        shared_files.write_text(tmp_path / "outbox" / pending, "BUSY")
    calls = []
    supervisor.precise_kill = lambda name, record: calls.append(record["pid"]) or True
    supervisor.cmd_tick(args)
    saved = json.loads(shared_files.read_text(args.registry))["sessions"]["lane"]
    assert saved["pending_exit"] is None
    assert saved["state"] == ("awake" if busy else "asleep")
    assert calls == ([] if busy else [pid])


@pytest.mark.parametrize("confirmed", [True, False])
def test_tick_verifies_compaction_before_retrying(supervisor, shared_files, tmp_path, confirmed):
    supervisor.COMPACT_AFTER = 10
    args = SimpleNamespace(registry=tmp_path / "registry.json")
    transcript = tmp_path / "transcript"
    shared_files.write_text(transcript, "")
    supervisor.alive = lambda pid: True
    entry = {"mail": str(tmp_path), "pid": 1, "state": "awake", "transcript": str(transcript),
             "launched_at": shared_files.clock.now()}
    shared_files.write_text(args.registry, json.dumps({"sessions": {"lane": entry}}))
    shared_files.clock.sleep(11)
    supervisor.cmd_tick(args)
    attempt = shared_files.clock.now()
    if confirmed:
        shared_files.write_text(transcript, '{"type":"compact_boundary"}')
    shared_files.clock.sleep(5)
    supervisor.cmd_tick(args)
    saved = json.loads(shared_files.read_text(args.registry))["sessions"]["lane"]
    assert saved["compact_try"] == (attempt if confirmed else attempt + 5)
    assert saved.get("compact_fail", 0) == int(not confirmed)
    assert ("compacted_at" in saved) == confirmed
