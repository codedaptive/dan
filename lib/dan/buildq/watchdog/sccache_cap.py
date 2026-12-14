import tomllib

from dan.buildq.watchdog.manifests import manifests
from dan.buildq.watchdog.size_bytes import size_bytes


def sccache_cap(ports, teams=None, devlop=None, config=None):
    """sccache's cap in bytes: the smallest SCCACHE_CACHE_SIZE a team's [env] sets (Bob, 2026-11-11: 80G for the one
    machine-wide cache; the server takes it from the environment of the build that starts it), else the config
    file's [cache.disk] size; None when neither says."""
    sizes = []
    for m in manifests(ports, teams, devlop):
        try:
            env = ports.files.read_manifest(m).get("env") or {}
        except (OSError, ValueError):
            continue
        n = size_bytes(env.get("SCCACHE_CACHE_SIZE"))
        if n:
            sizes.append(n)
    if sizes:
        return min(sizes)
    try:
        return int(tomllib.loads(ports.files.read_text(config or (ports.home / "Library" / "Application Support" / "Mozilla.sccache" / "config")))["cache"]["disk"]["size"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
