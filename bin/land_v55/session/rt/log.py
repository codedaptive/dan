host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def log(msg):
    print(f"{host.stamp()} {msg}", flush=True)
