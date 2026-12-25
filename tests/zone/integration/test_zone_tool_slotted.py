# codechi:test zit
"""Zone checks and fallback runs take a build slot."""
import os
import sys
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from io import StringIO

import pytest
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.testing.zone import QueueRunner
from dan.zone.cmd_check import cmd_check
from dan.zone.cmd_job_submit import cmd_job_submit
from dan.zone.cmd_test_run import cmd_test
from dan.zone.run_here import fallback_child, run_here


@pytest.mark.parametrize("operation,mode,code,expected", [
    pytest.param("check", "slot", 0, 0, id="check-clean"),
    pytest.param("submit", "slot", 0, 0, id="submit-clean"),
    pytest.param("check", "local", 0, 0, id="check-local-bin"),
    pytest.param("check", "make", 0, 0, id="check-make"),
    pytest.param("check", "target", 0, 0, id="check-target"),
    pytest.param("check", "target-fault", 7, 7, id="check-target-fault"),
    pytest.param("check", "fault", 7, 7, id="check-slot-7"),
    pytest.param("check", "fault", 2, 7, id="check-slot-2"),
    pytest.param("check", "fault", 4, 7, id="check-slot-4"),
    pytest.param("submit", "fault", 7, 7, id="submit-slot-7"),
    pytest.param("submit", "fault", 2, 7, id="submit-slot-2"),
    pytest.param("submit", "fault", 4, 7, id="submit-slot-4"),
    pytest.param("check", "child", 1, 1, id="check-child-1"),
    pytest.param("check", "child", 7, 1, id="check-child-7"),
    pytest.param("check", "missing", 0, 2, id="check-no-slot"),
    pytest.param("submit", "missing", 0, 2, id="submit-no-slot"),
    pytest.param("check", "held", 0, 0, id="check-held-ticket"),
    pytest.param("check", "held-missing", 0, 0, id="check-held-ticket-no-slot"),
])
def test_type_check_slotted(check_repo, live_zone_pid, operation, mode, code, expected):
    checkout, folder, log, status = check_repo
    p = replace(checkout.ports, cwd=folder)
    checkout.ports = p
    no_fallback = env_name("CODETEAM_SLOT_NO_FALLBACK")
    p.env.pop(no_fallback, None)
    queue = QueueRunner(checkout)
    p.files.ensure_folder(p.queue)
    p.files.lock(p.queue / ".runner.lock")
    queue.beat()
    slot = str(p.home / ".local/bin/codeteam-slot") if mode == "local" else "/tools/codeteam-slot"
    lookups, calls, inner, envs = [], [], [], []

    def which(name, path=None):
        lookups.append((name, path))
        if name != "codeteam-slot" or mode in ("missing", "held-missing"):
            return None
        if mode == "local" and path != str(p.home / ".local/bin"):
            return None
        return slot

    p.which = which
    ticket_key = env_name("CODETEAM_BUILDQ_TICKET")
    if mode in ("held", "held-missing"):
        p.env[ticket_key] = "held"
        queue.save({"ticket": "held", "state": "running", "pid": p.pid, "started": p.clock.now()})
        assert p.held_ticket(p.env)
    status[0] = code if mode == "child" else 0
    shell = p.proc.programs["sh"]

    def sh(call):
        inner.append(call.argv)
        envs.append(dict(call.env))
        return shell(call)

    def slot_program(call):
        calls.append(call.argv)
        if mode == "fault":
            return 0, Result(code, stderr=b"ccdan slot: no build slot\n")
        return p.proc.programs[call.argv[3]](replace(call, argv=call.argv[3:]))

    p.proc.programs["sh"] = sh
    p.proc.programs[slot] = slot_program
    if mode == "make":
        p.env.pop("ZONE_CHECK_CMD")
        p.proc.programs["make"] = lambda call: (inner.append(call.argv) or envs.append(dict(call.env)) or 0, Result(0))
    if mode in ("target", "target-fault"):
        p.env["ZONE_CHECK_TARGET"] = "x86_64-unknown-linux-gnu"
        p.proc.programs["rustc"] = lambda call: (0, Result(0, b"rustc 1.88\n"))
        p.proc.programs[str(p.root / "bin/cargo")] = lambda call: (
            inner.append(call.argv) or envs.append(dict(call.env)) or 0,
            Result(code, stderr=b"ccdan slot: queue folder not writable; ARGV did not start\n" if code else b""))

    result = (checkout.run(cmd_check, "pkg") if operation == "check" else
              checkout.run(cmd_job_submit, "--key", "one pkg", "--", "true"))
    output = result.stdout + result.stderr
    assert result.returncode == expected
    if mode == "target-fault":
        assert "ccdan slot: queue folder not writable; ARGV did not start\n" in output
        assert "did not run" in output
    if mode in ("target", "target-fault"):
        assert len(envs) == 1 and envs[0].get(no_fallback) == "1"
    if operation == "check" and mode in ("slot", "make", "held"):
        assert envs and all(no_fallback not in env for env in envs)
    if operation == "submit":
        jobs = list(queue.jobs().values())
        assert len(jobs) == (1 if mode == "slot" else 0)
        if jobs:
            assert jobs[0]["state"] == "queued"
    if mode == "missing":
        assert "codeteam-slot" in output and "tool fault" in output
        assert inner == [] and calls == []
        assert ("codeteam-slot", str(p.home / ".local/bin")) in lookups
        return
    if mode == "fault":
        assert "ccdan slot: no build slot" in output
        assert len(calls) == 1 and inner == []
        return
    if mode in ("held", "held-missing"):
        assert calls == []
        assert inner == [("sh", "-c", 'check-args "$@"', "zone-check", "pkg/test_a.py", "--wo", "r1")]
        return
    if mode in ("target", "target-fault"):
        assert calls == []
        assert inner == [(str(p.root / "bin/cargo"), "check", "--manifest-path", "pkg/Cargo.toml",
                          "--all-targets", "--target", "x86_64-unknown-linux-gnu")]
        return
    if mode == "make":
        assert inner == [("make", "-n", "--no-print-directory", "check"),
                         ("make", "--no-print-directory", "check")]
        assert calls == [(slot, "--always", "--", "make", "--no-print-directory", "check")]
        return
    expected_inner = ("sh", "-c", 'check-args "$@"', "zone-check", "pkg/test_a.py", "--wo", "r1")
    assert inner == [expected_inner]
    assert calls == [(slot, "--always", "--", *expected_inner)]
    if mode == "local":
        assert ("codeteam-slot", str(p.home / ".local/bin")) in lookups
    if mode == "child":
        assert "FAILS" in output


@pytest.mark.parametrize("ticketed,mode,code,expected,state", [
    pytest.param(True, "spawn", 0, 0, "done", id="spawn-argv"),
    pytest.param(True, "fault", 7, 7, "broken", id="slot-7"),
    pytest.param(True, "fault", 2, 7, "broken", id="slot-2"),
    pytest.param(True, "fault", 4, 7, "broken", id="slot-4"),
    pytest.param(True, "child", 3, 3, "done", id="child-3"),
    pytest.param(True, "missing", 0, 2, "broken", id="no-slot"),
    pytest.param(False, "child", 3, 3, None, id="no-ticket"),
    pytest.param(False, "output", 0, 0, None, id="no-ticket-output"),
    pytest.param(False, "fault", 7, 7, None, id="no-ticket-slot-7"),
    pytest.param(False, "missing", 0, 2, None, id="no-ticket-no-slot"),
])
def test_fallback_slotted(runner, live_zone_pid, capfd, ticketed, mode, code, expected, state):
    p = runner.p
    p.proc.files = p.files
    q = p.queue
    ticket = "20990101-000000-abcdef" if ticketed else None
    ticket_key = env_name("CODETEAM_BUILDQ_TICKET")
    jobs_key = env_name("CODETEAM_BUILD_JOBS")
    p.env[ticket_key] = "stale-parent-ticket"
    p.env[jobs_key] = "99"
    build_jobs_calls = []

    def build_jobs(job):
        build_jobs_calls.append(job)
        return 6

    p.build_jobs = build_jobs
    p.files.ensure_folder(q)
    if ticket:
        runner.save({"ticket": ticket, "kind": "run", "class": "dev", "state": "running",
                     "submitted": p.clock.now(), "key": "", "command": ["probe"],
                     "worktree": str(p.cwd), "test_flags": [], "record": None,
                     "pid": p.pid, "pid_stamp": p.clock.now(), "fallback": True})
    slot = "/tools/codeteam-slot"
    lookups, calls, children, probes = [], [], [], []

    def which(name, path=None):
        lookups.append((name, path))
        return slot if name == "codeteam-slot" and mode != "missing" else None

    def probe(call):
        probes.append(call)
        return 0, Result(code if mode == "child" else 0)

    def python(call):
        children.append(call)
        child_ports = replace(p, env=call.env)
        if ticket:
            rc = fallback_child(call.argv[2], call.argv[3], list(call.argv[4:]), ports=child_ports)
        else:
            out, err = StringIO(), StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                if mode == "output":
                    print("child stdout line")
                    print("child stderr line", file=sys.stderr)
                rc = cmd_test(list(call.argv[3:]), ports=child_ports)
            return 0, Result(rc, out.getvalue().encode(), err.getvalue().encode())
        return 0, Result(rc)

    def slot_program(call):
        calls.append(call)
        if mode == "fault":
            return 0, Result(code, stderr=b"ccdan slot: no build slot\n")
        return python(replace(call, argv=call.argv[3:]))

    p.which = which
    p.proc.programs[slot] = slot_program
    p.proc.programs[sys.executable] = python
    p.proc.programs["probe"] = probe
    forwarded, pending = [], []
    snapshot = None
    if mode == "output":
        original_pump = p.proc.pump

        def pump(pid, timeout):
            nonlocal snapshot
            if not forwarded:
                _, chunks = original_pump(pid, timeout)
                pending.extend(chunks)
            else:
                snapshot = capfd.readouterr()
            chunk = pending.pop(0)
            forwarded.append(chunk)
            os.write(*chunk)
            return bool(pending), [chunk]

        p.proc.pump = pump
    rc = run_here(q, ticket, "queue unavailable", ["--", "probe"], ports=p)
    captured = capfd.readouterr()
    output = captured.out + captured.err
    assert rc == expected
    if mode == "output":
        assert len(forwarded) == 2
        assert forwarded[0][0] == 1 and b"child stdout line\n" in forwarded[0][1]
        assert forwarded[1][0] == 2 and b"child stderr line\n" in forwarded[1][1]
        everything = snapshot.out + snapshot.err + captured.out + captured.err
        for line in ("child stdout line\n", "child stderr line\n"):
            assert everything.count(line) == 1, line
        assert snapshot.out.count("child stdout line\n") == 1
        assert "child stdout line" not in captured.out
        assert captured.err.count("child stderr line\n") == 1
    if not ticket and mode == "fault":
        assert "zone-tool: the fallback run got no build slot (codeteam-slot exited 7): ccdan slot: no build slot; it did not run" in captured.err
    if ticket:
        job = runner.jobs()[ticket]
        assert job["state"] == state
        if mode == "fault":
            assert "ccdan slot: no build slot" in output
            assert "ccdan slot: no build slot" in job["reason"]
        if mode == "child":
            assert job["exit"] == 3
    if mode == "missing":
        assert "codeteam-slot" in output and "tool fault" in output
        assert calls == [] and children == [] and probes == []
        assert ("codeteam-slot", str(p.home / ".local/bin")) in lookups
        return
    assert len(calls) == 1
    assert calls[0].env.get(jobs_key) == "6"
    assert len(build_jobs_calls) == 1
    if ticket:
        assert isinstance(build_jobs_calls[0], dict)
        assert build_jobs_calls[0]["ticket"] == ticket
    else:
        assert build_jobs_calls[0] is None
    if ticket:
        assert calls[0].argv == (slot, "--always", "--", sys.executable, p.fallback,
                                 str(q), ticket, "--", "probe")
        assert ticket_key not in calls[0].env
    else:
        assert calls[0].argv == (slot, "--always", "--", sys.executable,
                                 str(p.root / "bin/zone-tool"), "test", "--", "probe")
    if mode == "fault":
        assert children == [] and probes == []
    else:
        assert len(children) == 1 and len(probes) == 1


def test_fallback_child_ticket(runner, live_zone_pid):
    p = runner.p
    ticket = "20990101-000000-abcdef"
    ticket_key = env_name("CODETEAM_BUILDQ_TICKET")
    p.env.pop(ticket_key, None)
    p.files.ensure_folder(p.queue)
    runner.save({"ticket": ticket, "kind": "run", "class": "dev", "state": "running",
                 "submitted": p.clock.now(), "key": "", "command": ["probe"],
                 "worktree": str(p.cwd), "test_flags": [], "record": None,
                 "pid": p.pid, "pid_stamp": p.clock.now(), "fallback": True})
    seen = []

    def probe(call):
        seen.append(call.env.get(ticket_key))
        return 0, Result(0)

    p.proc.programs["probe"] = probe
    assert fallback_child(str(p.queue), ticket, ["--", "probe"], ports=p) == 0
    assert seen == [ticket]
    assert runner.jobs()[ticket]["state"] == "done"
