# codechi:test zit
"""Cancellation stops fallback runs and records their exit."""
from contextlib import contextmanager

import pytest
from dan.model.errors import LockStall
from dan.model.job_claim import JobClaim
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.zone.claim_fallback import claim_fallback
from dan.zone.cmd_job_cancel import cmd_job_cancel
from dan.zone.cmd_job_submit import cmd_job_submit
from dan.zone.job_claim_marker import job_claim_marker


@pytest.mark.parametrize("path,expected_exit", [
    ("in-process", -15),
    ("client-gone", -15),
    ("stalled-claim", "unknown"),
    ("double-fault", "unknown"),
])
def test_fallback_cancel_stops_run(runner, path, expected_exit):
    from dan.zone.run_here import fallback_child

    p = runner.p
    p.files.ensure_folder(p.queue)
    p.files.lock(p.queue / ".runner.lock")
    runner.beat(1000)

    def sleep(call):
        p.clock.call_later(1, lambda: cmd_job_cancel([next(iter(runner.jobs()))], ports=p))
        return 3600, Result(0)

    p.proc.programs["sleep"] = sleep
    if path == "in-process":
        rc = runner.repo.run(cmd_job_submit, "--class", "dev", "--wait", "0", "--", "sleep", "3600").returncode
    else:
        ticket = "20990101-000000-abcdef"
        runner.save({"ticket": ticket, "kind": "run", "class": "dev",
                     "state": "queued" if path in ("stalled-claim", "double-fault") else "running",
                     "submitted": p.clock.now(), "key": "", "command": ["sleep", "3600"],
                     "worktree": str(p.cwd), "test_flags": [], "record": str(p.cwd / ".test-record.json"),
                     "pid": None, **({"fallback": True} if path == "client-gone" else {})})
        if path == "stalled-claim":
            p.files.write(job_claim_marker(p.queue, ticket), JobClaim(42, "fake-host", p.clock.now()).format())
        if path == "double-fault":
            original_lock = p.rules.queue_lock
            original_create = p.files.create_exclusive

            @contextmanager
            def stalled(ports, q, ticket=None):
                raise LockStall(ticket, 30)
                yield

            def denied(*args, **kwargs):
                raise PermissionError(13, "denied")

            p.rules.queue_lock = stalled
            p.files.create_exclusive = denied
            assert claim_fallback(p.queue, ticket, "runner unavailable", p.cwd / ".test-record.json", ports=p) is True
            p.rules.queue_lock = original_lock
            p.files.create_exclusive = original_create
            job, = runner.jobs().values()
            assert job["state"] == "queued" and not job.get("fallback")
            assert not p.files.exists(job_claim_marker(p.queue, ticket))
        p.env[env_name("CODETEAM_BUILDQ_TICKET")] = ticket
        rc = fallback_child(str(p.queue), ticket, ["--", "sleep", "3600"], ports=p)
    assert rc == -15
    job, = runner.jobs().values()
    assert job["state"] == "broken"
    assert job["reason"] == "cancelled"
    assert job["exit"] == expected_exit
    if path == "stalled-claim":
        assert not p.files.exists(job_claim_marker(p.queue, ticket))
