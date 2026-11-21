import re
import tomllib
from pathlib import Path

from buildq.watchdog.constants import SCCACHE_CONFIG
from buildq.watchdog.manifests import manifests


def size_bytes(text):
    """An sccache size ("80G", "512M", "1T" or plain bytes) in bytes; sccache's K, M, G and T are binary."""
    m = re.fullmatch(r"\s*(\d+)\s*([KMGT]?)\s*", str(text or ""))
    return int(m[1]) * 1024 ** " KMGT".index(m[2] or " ") if m else None


def sccache_cap(teams=None, devlop=None, config=None):
    """sccache's cap in bytes: the smallest SCCACHE_CACHE_SIZE a team's [env] sets (Bob, 2026-11-11: 80G for the one
    machine-wide cache; the server takes it from the environment of the build that starts it), else the config
    file's [cache.disk] size; None when neither says."""
    sizes = []
    for m in manifests(teams, devlop):
        try:
            env = tomllib.loads(m.read_text()).get("env") or {}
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
