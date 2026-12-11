"""say: one timestamped progress line."""
import time


def say(msg):
    print(f"{time.strftime('%H:%M:%S')} {msg}", flush=True)
