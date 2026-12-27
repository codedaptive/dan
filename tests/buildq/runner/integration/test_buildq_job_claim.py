# codechi:test zit
import errno

import pytest

from dan.buildq.job_claim_marker import JobClaimMarker
from dan.buildq.runner.constants import JOB_RAISES
from dan.model.errors import FileError, LockStall
from dan.model.job_claim import JobClaim
from dan.paths.fault_log import fault_log_path


def test_runner_skips_claimed(world, runner, ports, monkeypatch):
    world.put("job")
    marker = world.q / "job.claim"
    claim = JobClaim(31337, "testhost", 1_800_000_000).format()
    ports.files.write_text(marker, claim)
    monkeypatch.setattr(ports.proc, "pid_alive", lambda pid, started=None: pid == 31337)

    runner.tick()

    assert world.read("job")["state"] == "queued"
    assert world.marks == {}
    assert ports.files.exists(marker)
    assert ports.files.read_text(marker) == claim


def test_runner_claims_then_runs(world, runner, ports):
    world.put("job")
    marker = world.q / "job.claim"

    runner.tick()

    assert world.read("job")["state"] == "running"
    assert ports.files.exists(marker)
    assert JobClaim.parse(ports.files.read_text(marker)) == JobClaim(4242, "testhost", 1_800_000_000)
    assert len(world.marks["job"]) == 1
    world.finish("job")
    runner.tick()
    assert world.read("job")["state"] == "done"
    assert not ports.files.exists(marker)


def test_runner_claim_file_error_leaves_job_queued(world, runner, ports, monkeypatch):
    world.put("job")
    marker = world.q / "job.claim"

    def fail_claim(path, data):
        raise FileError(errno.EPERM, "hard links refused", str(path))

    monkeypatch.setattr(ports.files, "create_exclusive", fail_claim)
    for _ in range(JOB_RAISES):
        runner.tick()

    job = world.read("job")
    assert job["state"] == "queued"
    assert job.get("reason") is None
    assert world.marks == {}
    assert not ports.files.exists(marker)
    assert "job" not in runner.raise_counts
    assert "job" not in runner.raised
    lines = ports.files.read_text(fault_log_path(ports.home)).splitlines()
    assert any(str(marker) in line and "hard links refused" in line for line in lines)


@pytest.mark.parametrize("state, marker_text, alive, expected_state, removed, reason", [
    pytest.param("queued", JobClaim(31337, "testhost", 1_800_000_000).format(), False,
                 "broken", True,
                 "claimed by pid 31337 on testhost, which ended without running or settling the job",
                 id="dead-local"),
    pytest.param("queued", JobClaim(31337, "testhost", 1_800_000_000).format(), True,
                 "queued", False, None, id="live-local"),
    pytest.param("queued", "not a claim", False, "queued", False, None, id="unparseable"),
    pytest.param("queued", JobClaim(31337, "otherhost", 1_800_000_000).format(), False,
                 "queued", False, None, id="dead-other-host"),
    pytest.param("done", JobClaim(31337, "testhost", 1_800_000_000).format(), False,
                 "done", False, None, id="already-done"),
])
def test_runner_settles_from_marker(world, runner, ports, monkeypatch,
                                    state, marker_text, alive, expected_state, removed, reason):
    world.put("job", state=state, finished=1_800_000_000 if state == "done" else None)
    marker = world.q / "job.claim"
    ports.files.write_text(marker, marker_text)
    monkeypatch.setattr(ports.proc, "pid_alive", lambda pid, started=None: alive and pid == 31337)

    runner.tick()

    saved = world.read("job")
    assert saved["state"] == expected_state
    assert saved["reason"] == reason
    assert ports.files.exists(marker) is not removed
    if not removed:
        assert ports.files.read_text(marker) == marker_text
    assert world.marks == {}


def test_tick_does_not_read_unlisted_marker(world, runner, ports, monkeypatch):
    world.put("job")
    marker = world.q / "job.claim"
    listing, read = ports.files.list_folder, ports.files.read_text
    listed, reads = [], []

    def list_folder(path):
        names = listing(path)
        if path == world.q and not listed:
            listed.append(True)
            ports.files.write_text(marker, JobClaim(31337, "testhost", 1_800_000_000).format())
        return names

    def read_text(path, **kwargs):
        if path == marker:
            reads.append(path)
        return read(path, **kwargs)

    monkeypatch.setattr(ports.files, "list_folder", list_folder)
    monkeypatch.setattr(ports.files, "read_text", read_text)
    monkeypatch.setattr(ports.proc, "pid_alive", lambda pid, started=None: False)
    runner.tick()
    assert listed
    assert len(reads) == 0
    assert world.read("job")["state"] != "broken"


def test_tick_signal_after_claim_removes_own(world, runner, ports, monkeypatch):
    world.put("job")
    claim = JobClaimMarker.claim

    def interrupt(marker, ticket, owner):
        assert claim(marker, ticket, owner)
        raise KeyboardInterrupt

    monkeypatch.setattr(JobClaimMarker, "claim", interrupt)
    with pytest.raises(KeyboardInterrupt):
        runner.tick()
    assert not ports.files.exists(world.q / "job.claim")
    assert world.read("job")["state"] == "queued"


def test_tick_create_raises_keeps_foreign(world, runner, ports, monkeypatch):
    world.put("job")
    marker = world.q / "job.claim"
    text = JobClaim(31337, "testhost", 1_800_000_000).format()
    ports.files.write_text(marker, text)
    monkeypatch.setattr(ports.proc, "pid_alive", lambda pid, started=None: pid == 31337)
    create, attempts = ports.files.create_exclusive, []

    def create_exclusive(path, data):
        if path == marker:
            attempts.append(path)
            raise OSError("create failed")
        return create(path, data)

    monkeypatch.setattr(ports.files, "create_exclusive", create_exclusive)
    runner.tick()
    assert attempts
    assert ports.files.read_text(marker) == text
    assert world.read("job")["state"] == "queued"


@pytest.mark.parametrize("settle", ["stall", "raise"], ids=["stall-claimed-runs-once", "raise-claimed-runs-once"])
def test_tick_settled_claimed_job_cannot_start(world, runner, ports, monkeypatch, settle):
    world.put("job", **({"cost": "bad"} if settle == "raise" else {}))
    ports.files.write_text(world.q / "job.claim", JobClaim(31337, "testhost", 1_800_000_000).format())
    monkeypatch.setattr(ports.proc, "pid_alive", lambda pid, started=None: pid == 31337)
    if settle == "stall":
        runner.stall = LockStall("job", 0)
    for _ in range(JOB_RAISES if settle == "raise" else 1):
        runner.tick()
    assert world.read("job")["state"] == "broken"
    assert runner.queue.update("job", {"state": "running"}, expect="queued") is None
    assert world.read("job")["state"] == "broken"
    assert world.marks == {}
