"""ZUT for codeteam-buildq's idle exit (D506): `release_when_idle` lets go of Q/.runner.lock first, then lists the
queue once more, so a job whose client saw the lock held just before the exit is never left queued with no runner.
The queue is a fake with `all()`; the lock is a real flock on a file in tmp_path."""
import os
from pathlib import Path
import runpy
from types import SimpleNamespace

import pytest


SETUP = runpy.run_path(str(Path(__file__).with_name("buildq-pysetup.py")))
buildq, held = SETUP["buildq"], SETUP["held"]


def queue_of(*states):
    return SimpleNamespace(all=lambda: [{"ticket": f"t{n}", "state": s} for n, s in enumerate(states)])


# Each row: the job states the second listing finds, and whether the runner keeps going (holding the lock again).
IDLE_ROWS = {
    "idle-queue-releases-the-lock-and-exits": (("done", "broken"), False),
    "job-queued-after-the-tick-keeps-the-runner": (("done", "queued"), True),
    "running-job-keeps-the-runner": (("running",), True),
}


@pytest.mark.parametrize("states, keeps", IDLE_ROWS.values(), ids=IDLE_ROWS)
def test_release_when_idle(buildq, tmp_path, states, keeps):
    lock = buildq.take_runner_lock(tmp_path, False)
    assert held(tmp_path)
    again = buildq.release_when_idle(tmp_path, lock, queue_of(*states))
    assert (again is not None) == keeps
    assert held(tmp_path) == keeps
    if keeps:
        os.close(again)
        assert not held(tmp_path)


def test_the_lock_is_free_while_the_queue_is_listed(buildq, tmp_path):
    lock = buildq.take_runner_lock(tmp_path, False)
    seen = []
    listing = SimpleNamespace(all=lambda: seen.append(held(tmp_path)) or [])
    assert buildq.release_when_idle(tmp_path, lock, listing) is None
    assert seen == [False]


def test_a_new_runner_that_took_the_lock_first_wins(buildq, tmp_path, monkeypatch):
    lock = buildq.take_runner_lock(tmp_path, False)
    asked = []
    monkeypatch.setattr(buildq, "take_runner_lock", lambda q, wait: asked.append((q, wait)))
    assert buildq.release_when_idle(tmp_path, lock, queue_of("queued")) is None
    assert asked == [(tmp_path, False)]
