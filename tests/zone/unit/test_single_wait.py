# codechi:test zut
from dan.zone.wait_for_lock import wait_for_lock

SINGLE_WAIT = "zone-test: a run is already going in this worktree; waiting for its result"


def test_wait_for_lock_repeats_at_each_interval_until_taken():
    now = 0
    tries = 0
    sleeps = []
    said = []

    def try_lock():
        nonlocal tries
        tries += 1
        if tries > 1000:
            raise AssertionError("wait_for_lock did not stop after taking the lock")
        return tries == 1000

    def sleep(seconds):
        nonlocal now
        sleeps.append(seconds)
        now += seconds

    result = wait_for_lock(try_lock, lambda: now, sleep,
                           lambda line: said.append((now, line)), 150, 1)

    assert result is None
    assert tries == 1000
    assert sleeps == [1] * 999
    assert said == [(0, SINGLE_WAIT), (150, SINGLE_WAIT), (300, SINGLE_WAIT),
                    (450, SINGLE_WAIT), (600, SINGLE_WAIT), (750, SINGLE_WAIT),
                    (900, SINGLE_WAIT)]


def test_wait_for_lock_immediate_acquisition_is_silent():
    sleeps = []
    said = []

    result = wait_for_lock(lambda: True, lambda: 0, sleeps.append, said.append, 150, 1)

    assert result is None
    assert said == []
    assert sleeps == []
