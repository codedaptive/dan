# codechi:test zit
import pytest

from dan.model.job_claim import JobClaim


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
