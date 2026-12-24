# codechi:test zit
import pytest
from dan.buildq.slot.client import command


@pytest.mark.parametrize(
    "marker,value",
    [("CODETEAM_SLOT_HELD", "1"), ("CODETEAM_BUILDQ_TICKET", "ticket-1")],
)
@pytest.mark.parametrize(
    "tool,calls,expected",
    [
        ("cargo", [["build"], ["test"]], ["build", "test"]),
        ("swift", [["build", "-j", "2"], ["test", "-j", "2"]],
         ["build -j 2", "test -j 2"]),
        ("xcodebuild", [["-scheme", "S", "build", "-jobs", "2"],
                        ["-scheme", "S", "test", "-jobs", "2"]],
         ["-scheme S build -jobs 2", "-scheme S test -jobs 2"]),
    ],
    ids=["cargo", "swift", "xcodebuild"],
)
def test_nested_builds_use_parent_slot(ports, tmp_path, marker, value, tool, calls, expected):
    stub = tmp_path / "stub"
    ports.files.ensure_folder(stub)
    fake = stub / tool
    ports.files.write_atomic(fake, tool, mode=0o755)
    queue = tmp_path / "queue"
    ports.files.ensure_folder(queue)
    ports.env.update({"PATH": str(stub), "CODETEAM_QUEUE_DIR": str(queue), marker: value})
    commands = [command(ports, tool, args) for args in calls]
    assert [" ".join(argv[argv.index(str(fake)) + 1:]) for argv in commands] == expected
    assert ports.files.glob(queue, "*.json") == []
    if tool == "xcodebuild":
        assert len(commands) == 2
        assert all(argv[:2] == [ports.python, str(ports.root / "bin/buildq/slot/xcodebuild_watch.py")] for argv in commands)
    else:
        assert all(argv[0] == str(fake) for argv in commands)


@pytest.mark.parametrize(
    "jin2,related,stamp,has_pid,expected_calls",
    [(True, True, 0, True, []), (False, True, 0, True, ["ccjin"]), (True, False, 0, True, ["ccjin"]),
     (True, True, -10, True, ["ccjin"]), (True, True, 0, False, ["ccjin"])],
    ids=["jin2-ancestor", "not-jin2", "jin2-unrelated", "jin2-reused-pid", "jin2-no-pid"],
)
def test_ccjin_uses_only_its_own_runner_ticket(ports, tmp_path, monkeypatch, jin2, related, stamp, has_pid,
                                               expected_calls):
    import json
    from dan.buildq.slot import admission
    from dan.testing.buildq import child, process_listing

    job_pid = child(ports.proc, 0, 60)
    middle = child(ports.proc, 0, 60)
    ports.proc.processes[middle].parent = job_pid if related else 1
    ports.pid = child(ports.proc, 0, 60)
    ports.proc.processes[ports.pid].parent = middle
    process_listing(ports.proc)
    ticket = "ticket-1"
    queue = tmp_path / "queue"
    ports.files.ensure_folder(queue)
    job = dict(state="running", jin2=jin2, pid=job_pid if has_pid else None, started=ports.clock.now() + stamp)
    ports.files.write_text(queue / f"{ticket}.json", json.dumps(job))
    ports.env.update(ZONE_CCJIN="/tools/ccjin", CODETEAM_QUEUE_DIR=str(queue), CODETEAM_BUILDQ_TICKET=ticket)
    calls = []
    monkeypatch.setattr(admission, "wait_for_turn", lambda p, name, args, **kwargs: calls.append(name))
    args = ["prove", "--level", "zut"]
    assert command(ports, "ccjin", args) == ["/tools/ccjin", *args]
    assert calls == expected_calls
