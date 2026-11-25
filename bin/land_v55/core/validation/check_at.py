# check_at: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def check_at(team: Team, a: dict, h: str, group: str, before: Callable | None = None, suite: str | None = None,
             log: str | None = None) -> dict:
    """Push h, ensure land-check is current, then run the tier; the caller owns recording the result. suite and log
    pass through to run_land_check (a rerun alone with its own log, rerun_alone)."""
    # Only install_land_check makes a local tier's clone: install first when it is missing, or the push below fails
    # on every run and the clone is never made (D389, Orc-Codeteam-jj #4075).
    if a.get("local") and not Path(a["path"], ".git").exists() and (detail := ensure_land_check(team, a)) is not None:
        return {"hash": h, "result": "toolchain", "detail": detail, "time": now()}
    dest = a["path"] if a.get("local") else f"{a['host']}:{a['path']}"
    # --no-verify: a transport to codeteam's own check clone, not a push of the product (its pre-push gates and LFS
    # upload are for GitHub).
    push = git(team.repo, "push", "-q", "--force", "--no-verify", dest, f"{h}:refs/codeteam/check/{h[:12]}", check=False)
    if push.returncode:
        res = {"hash": h, "result": "error", "detail": f"push to {a['host']} failed: {push.stderr.strip()[:300]}"}
    elif (detail := ensure_land_check(team, a)) is not None:
        res = {"hash": h, "result": "toolchain", "detail": detail}
    else:
        disk = before(team, a) if before else None
        res = run_land_check(team, a, h, group, suite=suite, log=log)
        if disk is not None:
            res["disk"] = disk
    return res | {"time": now()}
