# recheck_row: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def recheck_row(M: str, wo: str, overlapping_wos: Iterable[str], zones: Iterable[str], time: str) -> dict:
    return {"time": time, "M": M, "wo": wo, "overlapping": list(overlapping_wos), "zones": sorted(zones)}
