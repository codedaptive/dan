# codechi:test zit
import json
from contextlib import contextmanager

import pytest
from dan.failures.parse_fault_line import parse_fault_line
from dan.model.errors import LockStall
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path
from dan.zone.claim_fallback import claim_fallback
from dan.zone.cmd_job_submit import cmd_job_submit
from dan.zone.update_job import update_job


TICKET = "20990101-000000-abcdef"


def _job(p):
    p.files.ensure_folder(p.queue)
    job = {"ticket": TICKET, "kind": "run", "class": "dev", "state": "queued",
           "submitted": p.clock.now(), "key": "", "command": ["probe"],
           "worktree": str(p.cwd / "job-tree"), "test_flags": [],
           "record": str(p.cwd / "record"), "fallback": False}
    p.files.write_atomic(p.queue / f"{TICKET}.json", json.dumps(job))


def _observe_locks(p, before=None, after=None):
    original = p.rules.queue_lock
    errors = []

    @contextmanager
    def lock(ports, q, ticket=None):
        if before is not None:
            before()
        try:
            with original(ports, q, ticket):
                yield
                if after is not None:
                    after()
        except LockStall as error:
            errors.append(error)
            raise

    p.rules.queue_lock = lock
    return errors


def _fault(p):
    lines = p.files.read_text(fault_log_path(p.home)).splitlines()
    records = [parse_fault_line(line) for line in lines]
    return next(record for record in records if record and record.tool == "zone-tool")


@pytest.mark.parametrize("check", [pytest.param("folder", id="job-worktree"),
                                   pytest.param("ticket", id="stall-ticket")])
def test_update_job_lock_fault(zone_ports, check):
    p = zone_ports
    _job(p)
    p.env[env_name("CODETEAM_BUILDQ_LOCK_WAIT")] = "0"
    token = p.files.lock(p.queue / ".lock")
    errors = _observe_locks(p)
    try:
        update_job(p.queue, TICKET, when="queued", state="running", ports=p)
    finally:
        p.files.unlock(token)
    if check == "folder":
        record = _fault(p)
        assert "lock-wait" in record.reason
        assert record.folder == str(p.cwd / "job-tree")
    else:
        assert [error.ticket for error in errors] == [TICKET]


@pytest.mark.parametrize("check", [pytest.param("folder", id="job-worktree"),
                                   pytest.param("ticket", id="stall-ticket")])
def test_claim_fallback_lock_fault(zone_ports, check):
    p = zone_ports
    _job(p)
    p.env[env_name("CODETEAM_BUILDQ_LOCK_WAIT")] = "0"
    token = p.files.lock(p.queue / ".lock")
    errors = _observe_locks(p)
    try:
        claim_fallback(p.queue, TICKET, "runner unavailable", p.cwd / "record", ports=p)
    finally:
        p.files.unlock(token)
    if check == "folder":
        record = _fault(p)
        assert "lock-wait" in record.reason
        assert record.folder == str(p.cwd / "job-tree")
    else:
        assert [error.ticket for error in errors] == [TICKET]


@pytest.mark.parametrize("case,check", [
    pytest.param("clear", "folder", id="clear-job-worktree"),
    pytest.param("clear", "ticket", id="clear-stall-ticket"),
    pytest.param("enqueue", "folder", id="enqueue-cwd"),
    pytest.param("enqueue", "ticket", id="enqueue-stall-ticket"),
])
def test_cmd_job_submit_lock_fault(runner, case, check):
    p = runner.p
    p.env[env_name("CODETEAM_BUILDQ_LOCK_WAIT")] = "0"
    p.files.ensure_folder(p.queue)
    p.files.lock(p.queue / ".runner.lock")
    p.nonce = lambda size: "abcdef"
    runner.beat(1000 if case == "clear" else 0)
    held = []
    if case == "clear":
        runner.save({"ticket": "busy", "kind": "run", "class": "dev", "state": "running",
                     "submitted": p.clock.now(), "key": "other", "command": ["other"],
                     "worktree": str(p.cwd / "job-tree"), "test_flags": [],
                     "record": str(p.cwd / "busy-record"), "pid": None})
        deadline = p.clock.now() + 1
        ready = []

        def after():
            jobs = [job for ticket, job in runner.jobs().items() if ticket != "busy"]
            if jobs and jobs[0]["worktree"] != str(p.cwd / "job-tree"):
                runner.save(jobs[0], worktree=str(p.cwd / "job-tree"))
            if p.clock.now() >= deadline:
                ready.append(True)

        def before():
            if ready and not held:
                held.append(p.files.lock(p.queue / ".lock"))
    else:
        first = runner.repo.run(cmd_job_submit, "--", "true")
        assert first.returncode == 0
        ticket = first.stdout.strip().splitlines()[-1]
        assert ticket in runner.jobs()
        p.files.remove(p.queue / f"{ticket}.json")
        held.append(p.files.lock(p.queue / ".lock"))
        before = after = None
    errors = _observe_locks(p, before, after)
    try:
        runner.repo.run(cmd_job_submit, "--wait", "1" if case == "clear" else "0", "--", "true")
    finally:
        for token in held:
            p.files.unlock(token)
    if case == "clear":
        ticket = next(ticket for ticket in runner.jobs() if ticket != "busy")
    if check == "folder":
        record = _fault(p)
        assert "lock-wait" in record.reason
        assert record.folder == str(p.cwd / "job-tree" if case == "clear" else p.cwd)
    else:
        assert [error.ticket for error in errors] == [ticket]
