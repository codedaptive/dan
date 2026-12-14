import tomllib
from dan.manifest import reader
from pathlib import Path

from buildq.watchdog.constants import SCCACHE_CONFIG
from buildq.watchdog.manifests import manifests
from buildq.watchdog.size_bytes import size_bytes


def sccache_cap(teams=None, devlop=None, config=None):
    """sccache's cap in bytes: the smallest SCCACHE_CACHE_SIZE a team's [env] sets (Bob, 2026-11-11: 80G for the one
    machine-wide cache; the server takes it from the environment of the build that starts it), else the config
    file's [cache.disk] size; None when neither says."""
    sizes = []
    for m in manifests(teams, devlop):
        try:
            env = reader.loads(m.read_text()).get("env") or {}
        except (OSError, ValueError):
            continue
        n = size_bytes(env.get("SCCACHE_CACHE_SIZE"))
        if n:
            sizes.append(n)
    if sizes:
        return min(sizes)
    try:
        return int(tomllib.loads(Path(config or SCCACHE_CONFIG).read_text())["cache"]["disk"]["size"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
