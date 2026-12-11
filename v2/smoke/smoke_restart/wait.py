"""wait: poll a check every 3 s until it holds or the time runs out."""
import time

from .say import say


def wait(what, fn, timeout):
    say(f"waiting: {what} (up to {timeout}s)")
    t0 = time.time()
    while time.time() - t0 < timeout:
        if fn():
            return True, int(time.time() - t0)
        time.sleep(3)
    return False, int(time.time() - t0)
