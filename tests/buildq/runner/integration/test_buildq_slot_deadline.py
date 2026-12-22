# codechi:test zit
import pytest
from dan.model.process import Result


@pytest.mark.parametrize("case,child,cls,elapsed,log_age", [
    pytest.param("reap", False, "dev", 1200, None, id="reap"),
    pytest.param("fault", True, "dev", 1200, None, id="fault-once"),
    pytest.param("keep", False, "dev", 1200, 200, id="recent-output"),
    pytest.param("end", True, "dev", 5400, None, id="wall-end"),
    pytest.param("g7", True, "land", 5400, 0, id="g7-wall"),
    pytest.param("reap-wall", False, "dev", 5400, None, id="reap-then-wall"),
    pytest.param("reap-again", False, "dev", 2500, None, id="reap-again"),
    pytest.param("xcode", False, "dev", 1200, None, id="xcodebuild-silent"),
    pytest.param("xcode", True, "dev", 1200, None, id="xcodebuild-silent-live-child"),
    pytest.param("full-g7", True, "dev", 5400, 0, id="full-g7"),
])
def test_reconcile_slot_deadline(ports, world, runner, monkeypatch, capsys, case, child, cls, elapsed, log_age):
    ports.proc.programs["codeteam-slot"] = lambda call: (20000, Result(0))
    ports.proc.programs["ccjin"] = lambda call: (20000, Result(0))
    ports.proc.programs["xcodebuild"] = lambda call: (20000, Result(0))
    ports.proc.programs["worker"] = lambda call: (20000, Result(0))
    name = "xcodebuild" if case == "xcode" else "ccjin"
    parent = ports.proc.start_job(["codeteam-slot", name], stream=False)
    tool = ports.proc.start_job([name], stream=False)
    ports.proc.processes[tool].parent = parent
    descendants = [tool]
    if child:
        worker = ports.proc.start_job(["worker"], stream=False)
        ports.proc.processes[worker].parent = tool
        descendants.append(worker)
    ports.clock.sleep(10)
    started = ports.clock.now()
    command = [name, "prove", "--full"] if case == "full-g7" else [name, "prove"]
    requeue = {"first_started": started, "requeued": 1} if case in ("reap-wall", "reap-again") else {}
    world.put("ticket-a9", cls, kind="slot", state="running", tool=name, command=command, pid=parent,
              started=started + 1300 if requeue else started, submitted=started - 10,
              lane="team", lane_reason="no stored time", **requeue)
    if case == "reap":
        world.put("earlier", team="team-b", submitted=started - 20)
        world.put("another", team="team-c", submitted=started - 5, requeued=1, front=True)
        world.put("previous", team="team-a", state="done", started=started - 1)
    else:
        world.put("later", submitted=started - 5)
    runner.jobs = {j["ticket"]: j for j in runner.queue.all()}
    kills = []
    kill_tree = ports.proc.kill_tree

    def observe(pid, sig):
        kills.append((pid, sig))
        kill_tree(pid, sig)

    monkeypatch.setattr(ports.proc, "kill_tree", observe)
    ports.clock.sleep(elapsed)
    if log_age is not None:
        log = world.q / "ticket-a9.log"
        ports.files.write_atomic(log, "progress")
        mtime = round((ports.clock.now() - log_age) * 1_000_000_000)
        ports.files.set_times_ns(log, mtime, mtime)
    runner.reconcile()
    saved = world.read("ticket-a9")
    if case in ("reap", "reap-again"):
        assert saved["state"] == "queued"
        assert "lane" not in saved and "lane_reason" not in saved
        assert (saved["started"], saved["requeued"], saved["pid"]) == (None, 1 if case == "reap" else 2, parent)
        assert saved["reason"].startswith("reaped:") and saved["front"] is True
        assert kills == [(tool, 9)]
        if case == "reap":
            assert [j["ticket"] for j in runner.class_order("dev", list(runner.jobs.values()))] == [
                "another", "earlier"]
        assert saved["first_started"] == started
    elif case == "fault":
        runner.reconcile()
        assert world.read("ticket-a9")["state"] == "running"
        assert kills == []
        err = capsys.readouterr().err
        assert err.count("silent-live-child") == 1
        assert err.count("ticket-a9") == 1
    elif case == "keep":
        assert saved["state"] == "running"
        assert kills == []
    elif case in ("end", "reap-wall"):
        assert saved["state"] == "broken"
        assert (saved["exit"], saved["exit_reason"]) == (-9, "killed by SIGKILL")
        assert saved["reason"].startswith("tool fault wall-time:")
        assert saved["fault"] == "wall-time"
        assert sorted(kills) == sorted((pid, 9) for pid in descendants)
        assert all(pid != parent for pid, _ in kills)
    else:
        assert saved["state"] == "running"
        assert kills == []
        if case == "xcode":
            assert "silent-live-child" not in capsys.readouterr().err
        ports.clock.sleep(4200 if case == "xcode" else 5400)
        runner.reconcile()
        saved = world.read("ticket-a9")
        assert saved["state"] == "broken"
        assert (saved["exit"], saved["exit_reason"]) == (-9, "killed by SIGKILL")
        assert saved["reason"].startswith("tool fault wall-time:")
        assert saved["fault"] == "wall-time"
        assert sorted(kills) == sorted((pid, 9) for pid in descendants)
