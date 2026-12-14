host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def alive(pid):
    if not pid:
        return False
    from dan.adapters.proc import ProcAdapter
    return ProcAdapter().pid_alive(pid)
