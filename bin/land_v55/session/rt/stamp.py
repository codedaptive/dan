host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def stamp(t=None):
    return host.dt.datetime.fromtimestamp(t or host.now()).astimezone().isoformat(timespec="seconds")
