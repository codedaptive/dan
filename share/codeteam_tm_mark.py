"""mark: a sticky Time Machine exclusion on each folder through the API, for codeteam_tm.mark."""
from __future__ import annotations

host: object  # a live view of share/codeteam_tm.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_tm's behalf


def mark(paths: list[str]) -> list[str]:
    """Give each folder a sticky Time Machine exclusion; returns the ones that could not be marked through the API."""
    api = host._api()
    if api is None:
        return paths
    cf, cs = api
    left = []
    for p in paths:
        b = host.os.fsencode(p)
        url = cf.CFURLCreateFromFileSystemRepresentation(None, b, len(b), True)
        if not url:
            left.append(p)
            continue
        try:
            if cs.CSBackupSetItemExcluded(url, True, False) != 0:
                left.append(p)
        finally:
            cf.CFRelease(url)
    return left
