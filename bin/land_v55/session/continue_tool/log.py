host: object  # set by bin/codeteam-continue before this file runs: its globals, read at call time

__all__ = ('LOG', 'log')

LOG = host.HOME / "scratchpad" / "continue.log"


def log(msg):
    host.LOG.parent.mkdir(parents=True, exist_ok=True)
    with host.LOG.open("a") as f:
        f.write(f"{host.time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
