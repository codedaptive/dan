host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def now():
    return host.time.time()
