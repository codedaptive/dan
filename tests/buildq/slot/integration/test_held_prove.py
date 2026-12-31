# codechi:test zit
import pytest
from dan.paths.env_name import env_name
from dan.testing.buildq import held_slot


@pytest.mark.parametrize("args,exits,expected,runs,remains,jin,owner", [
    pytest.param(["prove"], [5, 0], 0, 2, False, None, False, id="repeat-success"),
    pytest.param(["prove", "--json"], [5, 0], 5, 1, True, None, False, id="json-no-repeat"),
    pytest.param(["prove"], [5, 5], 5, 2, True, None, False, id="repeat-work-remains"),
    pytest.param(["prove"], [0], 0, 1, False, None, False, id="success"),
    pytest.param(["prove"], [3], 3, 1, False, None, False, id="failure"),
    pytest.param(["prove"], [-15], -15, 1, False, None, False, id="signal"),
    pytest.param(["prove"], [5, -15], -15, 2, False, None, False, id="repeat-signal"),
    pytest.param(["prove"], [4], 4, 1, False, 2, True, id="jin2-exit-four-held-owner"),
    pytest.param(["prove"], [4], 4, 1, False, 2, False, id="jin2-exit-four-no-owner"),
    pytest.param(["prove"], [4], 4, 1, False, 2, "gone", id="jin2-exit-four-owner-gone"),
    pytest.param(["prove"], [4], 4, 1, False, 2, "different", id="jin2-exit-four-owner-worktree"),
    pytest.param(["prove"], [4], 4, 1, False, 2, "locked", id="jin2-exit-four-owner-lock-wait"),
    pytest.param(["prove"], [4], 4, 1, False, 2, "queued-locked", id="jin2-queued-owner-lock-wait"),
    pytest.param(["prove"], [4], 4, 1, False, 1, True, id="jin1-exit-four-held-owner"),
])
def test_held_prove(ports, world, capsys, args, exits, expected, runs, remains, jin, owner):
    from dan.buildq.slot.forward_signals import ForwardSignals
    from dan.buildq.slot.held_prove import held_prove
    from dan.model.process import Result
    from dan.paths.fault_log import fault_log_path

    ports.git.init(str(ports.cwd))
    if jin is not None:
        manifest = ports.home / "example.toml"
        ports.files.write_text(manifest, f"[land]\njin = {jin}\n")
        ports.env[env_name("CODETEAM_MANIFEST")] = str(manifest)
    if owner:
        held_slot(ports, world.q, ticket="O")
        worktree = ports.cwd.parent / "other-worktree" if owner == "different" else ports.cwd
        original = world.put("O", kind="slot", state="running", pid=ports.pid, worktree=str(worktree))
    if owner in ("locked", "queued-locked"):
        ports.env[env_name("CODETEAM_BUILDQ_LOCK_WAIT")] = "5"
    if "--json" in args:
        pump = ports.proc.pump

        def forward_output(pid, timeout):
            opened, chunks = pump(pid, timeout)
            for fd, data in chunks:
                ports.write_stream(fd, data)
            return opened, chunks

        ports.proc.pump = forward_output
    through_entry = owner is True and jin == 2
    events = []
    if through_entry:
        from dan.buildq.slot.client import command

        class SharedSync:
            def before_slot(self, cwd, env):
                events.append(("sync", cwd))
                env.pop("TEST_SYNC_HANDOFF")
                return True

        ports.ting_sync = lambda operation_id, env: SharedSync()
        ports.env.update({"ZONE_CCJIN": "/tools/ccjin", "TEST_SYNC_HANDOFF": "completed", "KEEP_CHILD_VALUE": "kept"})
        argv = command(ports, "ccjin", args)
        assert argv[2:] == ["--held-prove", "/tools/ccjin", *args]
        ports.proc.env = dict(ports.env)
    calls = []
    def run(call):
        calls.append(call.argv)
        if through_entry:
            events.append(("prove", dict(call.env)))
        if owner == "gone":
            ports.files.remove(world.q / "O.json")
        if owner in ("locked", "queued-locked"):
            lock = ports.files.lock(world.q / ".lock")
            ports.clock.call_later(5.1 if owner == "queued-locked" else 10, lambda: ports.files.unlock(lock))
        return 0, Result(exits[len(calls) - 1] if len(calls) <= len(exits) else 99,
                         b'{"report": 1}\n' if "--json" in args else b"")
    ports.proc.programs["/tools/ccjin"] = run
    started = ports.clock.monotonic()
    if owner == "queued-locked":
        from dan.buildq.slot.run_slot_job import run_slot_job

        result = run_slot_job(ports, ForwardSignals(ports), world.q / "O.json", "/tools/ccjin", ["prove"])
        job = world.read("O")
        assert (job["state"], job["exit"], job.get("reason")) == (
            "broken", 4, "ccjin prove exited 4: Jin's setup needs creator")
    else:
        result = held_prove(ports, ForwardSignals(ports), "/tools/ccjin", args)
    assert result == expected
    assert calls == [("/tools/ccjin", *args)] * runs
    if through_entry:
        assert [event[0] for event in events] == ["sync", "prove"]
        assert events[0][1] == ports.cwd
        assert "TEST_SYNC_HANDOFF" not in events[1][1]
        assert events[1][1]["KEEP_CHILD_VALUE"] == "kept"
    output = capsys.readouterr()
    if "--json" in args:
        assert output.out == '{"report": 1}\n'
    err = output.err
    assert (f"Work remains in {ports.cwd}" in err) is remains
    reason = "ccjin prove exited 4: Jin's setup needs creator"
    assert err.count(reason) == int(jin == 2 and expected == 4)
    path = fault_log_path(ports.home)
    if jin == 2 and expected == 4:
        if owner == "locked":
            assert ports.clock.monotonic() - started == 5
            assert world.read("O") == original
            lines = ports.files.read_text(path).splitlines()
            assert len(lines) == 1 and "lock-wait" in lines[0]
            assert reason in lines[0]
        else:
            if owner and owner != "gone":
                job = world.read("O")
                assert (job["state"], job["exit"], job["reason"]) == ("broken", 4, reason)
            assert ports.files.exists(path)
            lines = ports.files.read_text(path).splitlines()
            assert len(lines) == 1 and reason in lines[0]
            folder = worktree if owner and owner != "gone" else ports.cwd
            assert str(folder) in lines[0]
            if owner == "different":
                assert str(ports.cwd) not in lines[0]
    else:
        assert not ports.files.exists(path) or not ports.files.read_text(path)
        if owner:
            assert world.read("O") == original


