"""withdraw: take a zone's squash back out of review (settled S-25) with ccwuji, for codeteam_jj.withdraw."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def withdraw(repo, zone_folder, origin, zone, *, config=None, run=None, lock=None, keep=None) -> host.Squash:
    """Withdraw the zone's squash under zit_lock(repo, zone, lock=lock): the squash is the commit at
    refs/wuji/squash/<name>, where <name> is the zone without its zone/ prefix; with no such ref it raises JjError
    before `keep` and any write. `keep` (when given) runs once with that commit before any write, and an error it
    raises propagates with nothing written and the squash left in place. `ccwuji withdraw` then deletes the ref and
    moves no other; once it succeeds the S-2 record and the commit record are cleared. zone_folder and origin are not
    used, and the returned Squash (ccwuji's change ID, the withdrawn commit) is never conflicted."""
    if not origin:
        raise ValueError("an origin revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    # ccwuji names a zone without the "zone/" its branch carries.
    name = zone.removeprefix("zone/")
    with host.zit_lock(repo, zone, lock=lock):
        try:
            commit = host._git(["rev-parse", f"refs/wuji/squash/{name}"], repo, config, run).stdout.strip()
        except host.JjError as error:
            raise host.JjError(f"zone {zone} has no squash to withdraw") from error
        if keep is not None:
            keep(commit)
        answer = host.codeteam_ccwuji(["withdraw", name], repo, config=config, run=run)
        for prefix in (host.SQUASH_PREFIX, host.SQUASH_COMMIT_PREFIX):
            host._zone_file(repo, prefix, zone).unlink(missing_ok=True)
    return host.Squash(answer["change_id"], commit, False)
