# disk_check: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def disk_check(team: Team, a: dict) -> dict:
    if tier_host(a) is not None:  # remote_free_gib's measure is the macOS volume's; a shell tier has none
        return {"skipped": "wsl tier: no free-space measure"}
    free = remote_free_gib(a)
    if free is None:
        return {"error": "free space unreadable"}
    floor = a.get("disk_floor_gib", DISK_FLOOR_GIB)
    disk = {"free_gib": free, "floor_gib": floor, "cleaned": False}
    if free >= floor:
        return disk
    clean = ssh(a, floor_clean_command(a["path"], a.get("keep", [])))
    if clean.returncode:
        return disk | {"error": clean.stderr.strip() or "disk-floor clean failed"}
    disk["cleaned"] = True
    after = remote_free_gib(a)
    if after is None:
        return disk | {"error": "free space unreadable after cleaning"}
    return disk | {"free_after_gib": after}
