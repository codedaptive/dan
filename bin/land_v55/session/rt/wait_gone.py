host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def wait_gone(pid, seconds):
    end = host.now() + seconds
    while host.now() < end:
        if not host.alive(pid):
            return True
        host.time.sleep(0.5)
    return not host.alive(pid)
