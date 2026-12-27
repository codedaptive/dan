# codechi:test zit
"""Timed locks wait for a holder in another thread."""
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Event

from dan.ports.files import Files


def test_lock_timeout_other_thread(files: Files, record_folder):
    path = record_folder / "lock"
    held, release = Event(), Event()

    def hold():
        token = files.lock(path)
        assert token is not None
        try:
            held.set()
            release.wait(2)
        finally:
            files.unlock(token)

    def take():
        started = time.monotonic()
        token = files.lock(path, timeout=0.05)
        elapsed = time.monotonic() - started
        if token is not None:
            files.unlock(token)
        return token, elapsed

    with ThreadPoolExecutor(max_workers=2) as pool:
        holder = pool.submit(hold)
        try:
            assert held.wait(1)
            token, elapsed = pool.submit(take).result(timeout=1)
            assert token is None
            assert elapsed >= 0.049
            assert not holder.done()
        finally:
            release.set()
        holder.result(timeout=1)
    token = files.lock(path, timeout=1)
    assert token is not None
    files.unlock(token)
