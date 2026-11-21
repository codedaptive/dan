import time

from zone_guard.config import LANE, LOG, ZONE


def log(result, why=""):
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        with LOG.open("a") as f:
            f.write(f"{ts} | zone-guard | lane={LANE} | zone={ZONE} | result={result} | {why[:300]}\n")
    except OSError:
        pass
