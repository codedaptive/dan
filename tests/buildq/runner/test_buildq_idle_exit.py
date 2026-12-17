# codechi:test zit
"""ZUT for codeteam-buildq's idle exit (D506): `release_when_idle` lets go of Q/.runner.lock first, then lists the
queue once more, so a job whose client saw the lock held just before the exit is never left queued with no runner.
The queue and its locks share the same FakeFiles."""
from types import SimpleNamespace

import pytest
from dan.buildq.queue import Queue, store_job
from dan.buildq.runner import release_when_idle
from dan.buildq.runner.take_runner_lock import take_runner_lock
from dan.testing.buildq import job


def queue_of(ports, folder, *states):
    for index, state in enumerate(states):
        ticket = f"t{index}"
        store_job(ports, folder, ticket, job(ticket, state=state))
    return Queue(ports, folder)


# Each row: the job states the second listing finds, and whether the runner keeps going (holding the lock again).
IDLE_ROWS = {
    "idle-queue-releases-the-lock-and-exits": (("done", "broken"), False),
    "job-queued-after-the-tick-keeps-the-runner": (("done", "queued"), True),
    "running-job-keeps-the-runner": (("running",), True),
}


@pytest.mark.parametrize("states, keeps", IDLE_ROWS.values(), ids=IDLE_ROWS)
def test_release_when_idle(ports, held, tmp_path, states, keeps):
    lock = take_runner_lock(ports, tmp_path, False)
    assert held(tmp_path)
    again = release_when_idle.release_when_idle(ports, tmp_path, lock, queue_of(ports, tmp_path, *states))
    assert (again is not None) == keeps
    assert held(tmp_path) == keeps
    if keeps:
        ports.files.unlock(again)
        assert not held(tmp_path)


def test_the_lock_is_free_while_the_queue_is_listed(ports, held, tmp_path):
    lock = take_runner_lock(ports, tmp_path, False)
    seen = []
    listing = SimpleNamespace(all=lambda: seen.append(held(tmp_path)) or [])
    assert release_when_idle.release_when_idle(ports, tmp_path, lock, listing) is None
    assert seen == [False]


def test_a_new_runner_that_took_the_lock_first_wins(ports, tmp_path, monkeypatch):
    lock = take_runner_lock(ports, tmp_path, False)
    asked = []
    monkeypatch.setattr(release_when_idle, "take_runner_lock", lambda ports, q, wait: asked.append((q, wait)))
    assert release_when_idle.release_when_idle(ports, tmp_path, lock, queue_of(ports, tmp_path, "queued")) is None
    assert asked == [(tmp_path, False)]
