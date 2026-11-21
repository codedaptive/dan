# disk_check: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def disk_check(team: Team, a: dict) -> dict:
    df = ssh(a, f"df -Pk {clone_shell_path(a['path'])}")
    free = df_free_gib(df.stdout)
    if df.returncode or free is None:
        return {"error": df.stderr.strip() or "unreadable df output"}
    floor = a.get("disk_floor_gib", DISK_FLOOR_GIB)
    disk = {"free_gib": free, "floor_gib": floor, "cleaned": False}
    if free >= floor:
        return disk
    clean = ssh(a, floor_clean_command(a["path"], a.get("keep", [])))
    if clean.returncode:
        return disk | {"error": clean.stderr.strip() or "disk-floor clean failed"}
    disk["cleaned"] = True
    df = ssh(a, f"df -Pk {clone_shell_path(a['path'])}")
    after = df_free_gib(df.stdout)
    if df.returncode or after is None:
        return disk | {"error": df.stderr.strip() or "unreadable df output after cleaning"}
    return disk | {"free_after_gib": after}
