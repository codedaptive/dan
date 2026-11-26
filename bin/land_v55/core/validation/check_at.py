# check_at: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def check_at(team: Team, a: dict, h: str, group: str, before: Callable | None = None, suite: str | None = None,
             log: str | None = None) -> dict:
    """Push h, ensure land-check is current, then run the tier; the caller owns recording the result. suite and log
    pass through to run_land_check (a rerun alone with its own log, rerun_alone). A tier with a shell (tier_host)
    takes the push through that shell's git-receive-pack; an unknown shell refuses before the push, and a wsl tier with
    no toolchain_fp pinned returns a toolchain result, unpushed: it names the fingerprint to pin when the tier's probe
    (probed_toolchain_fp) answers, and says the fingerprint could not be probed when it does not. A local tier's clone
    first drops its refs/remotes/origin/* refs, which a --shared clone keeps after the source prunes their objects, so
    a push is not refused for a bad object that one of those remote-tracking refs names."""
    # Only install_land_check makes a local tier's clone: install first when it is missing, or the push below fails
    # on every run and the clone is never made (D389, Orc-Codeteam-jj #4075).
    if a.get("local") and not Path(a["path"], ".git").exists() and (detail := ensure_land_check(team, a)) is not None:
        return {"hash": h, "result": "toolchain", "detail": detail, "time": now()}
    if a.get("local"):
        _drop_origin_refs(a["path"])
    dest = a["path"] if a.get("local") else f"{a['host']}:{a['path']}"
    if (prefix := tier_host(a)) is not None and not a.get("toolchain_fp"):
        return {"hash": h, "result": "toolchain", "detail": _unpinned_detail(a), "time": now()}
    # --no-verify: a transport to codeteam's own check clone, not a push of the product (its pre-push gates and LFS
    # upload are for GitHub). --receive-pack is per push, not in GIT_SSH_COMMAND, which every push shares.
    receive = [] if prefix is None else [f"--receive-pack={prefix} git-receive-pack"]
    push = git(team.repo, "push", "-q", "--force", "--no-verify", *receive, dest, f"{h}:refs/codeteam/check/{h[:12]}",
               check=False)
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


def _unpinned_detail(a: dict) -> str:
    """One line for a wsl tier with no pin: toolchain_fp has nothing to hand land-check, so the tier's own probe
    names the value to pin."""
    if (fp := probed_toolchain_fp(a)) is None:
        return f"wsl tier {a['host']}: no toolchain_fp pinned and its fingerprint could not be probed; pin toolchain_fp in its settings"
    return f'wsl tier {a["host"]}: no toolchain_fp pinned; pin toolchain_fp = "{fp}" in its settings'


def _drop_origin_refs(path: str) -> None:
    """Delete every refs/remotes/origin/* in the clone at path. The listing's format reads no object, so a ref naming a
    pruned one is listed too; --no-deref deletes refs/remotes/origin/HEAD itself rather than the branch it points at.
    A failed drop is left to the push, which names what is wrong."""
    refs = git(path, "for-each-ref", "--format=delete %(refname)", "refs/remotes/origin/", check=False).stdout
    if refs:
        subprocess.run(["git", "-C", path, "update-ref", "--no-deref", "--stdin"], input=refs, capture_output=True,
                       text=True, env=dict(os.environ, **{LAND_TOOL_ENV: "1"}), check=False)
