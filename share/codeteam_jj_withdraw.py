"""withdraw: take a zone's squash back out of review (settled S-25), with jj or under history "mr" with mr, for
codeteam_jj.withdraw."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def withdraw(repo, zone_folder, origin, zone, *, config, run=None, lock=None, keep=None) -> host.Squash:
    """Hand the squash's commit ID to `keep` (when given), then abandon the zone's squash out, move the work made since
    it onto origin, set the zone bookmark to origin when there is no such work (else it stays on that work), put the
    folder's @ on a new change and clear the S-2 record and the commit record (settled S-25); raises FoldersOpen
    while another folder's working copy sits on the squash or its descendants, and Divergent when the squash's change
    has more than one visible commit, before `keep` and any write. The returned Squash's `conflicted` is whether any
    commit of the moved work (`<origin>..<zone>`) is conflicted, not the squash's own state.

    `keep` runs once, after the checks and before any write, so the squash's commit is kept before it is abandoned;
    an error it raises propagates with nothing written and the squash left in place.

    Under history "mr" the squash is the commit at refs/mortar/squash/<name>, where <name> is the zone without its
    zone/ prefix, and `mr withdraw` deletes that ref and moves no other; once it succeeds both records are cleared,
    zone_folder and origin are not used, and the returned Squash is never conflicted."""
    if not origin:
        raise ValueError("an origin revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    if host.history() == "mr":
        return _mr_withdraw(repo, zone, config, run, lock, keep)
    host._jj_dir(repo)
    host.require_version(zone_folder, config=config, run=run)
    with host.zit_lock(repo, zone, lock=lock):
        state = host._zone_file(repo, host.SQUASH_PREFIX, zone)
        squash_id = host._recorded(state)
        if not squash_id:
            raise host.JjError(f"zone {zone} has no squash to withdraw")
        place, commit = host._divergent._read_place(zone_folder, squash_id, origin, config, run,
                                                    retry="squash-withdraw")
        # A squash already in origin is published, and origin is never rewritten (settled S-1).
        if place in ("gone", "published"):
            raise host.JjError(f"zone {zone} has no squash out to withdraw: {squash_id}")
        # Abandoning the squash rebases every descendant of it, so a folder on any of them would move under its agent.
        host._refuse_open_folders(zone_folder, f"{squash_id}::", zone, config, run)
        if keep is not None:
            keep(commit)
        if not host._log(zone_folder, f"{squash_id}..{zone}", host._LIST_COMMITS, config, run).strip():
            # jj deletes a bookmark on the commit it abandons, so with no work above the squash the zone goes back to
            # origin first; done before the abandon, a failed abandon leaves the squash out for a rerun to finish.
            host._jj(["bookmark", "set", zone, "-r", origin, "--allow-backwards"], zone_folder, config, run)
        # Plain abandon: its children move onto its parent without the squash's content (jj 0.47.1).
        host._jj(["abandon", squash_id], zone_folder, config, run)
        host._jj(["new", zone], zone_folder, config, run)
        conflicted = bool(host._log(zone_folder, f"{origin}..{zone}", 'if(conflict, commit_id ++ "\\n")',
                                    config, run).strip())
        # Cleared last: a record left by a failed step names a squash that either is still out (a rerun finishes the
        # job) or is abandoned, which already reads as no squash out.
        state.unlink(missing_ok=True)
        host._zone_file(repo, host.SQUASH_COMMIT_PREFIX, zone).unlink(missing_ok=True)
        return host.Squash(squash_id, commit, conflicted)


def _mr_withdraw(repo, zone, config, run, lock, keep):
    # mr names a zone without the "zone/" its branch carries.
    name = zone.removeprefix("zone/")
    with host.zit_lock(repo, zone, lock=lock):
        try:
            commit = host._git(["rev-parse", f"refs/mortar/squash/{name}"], repo, config, run).stdout.strip()
        except host.JjError as error:
            raise host.JjError(f"zone {zone} has no squash to withdraw") from error
        if keep is not None:
            keep(commit)
        answer = host.codeteam_mr(["withdraw", name], repo, config=config, run=run)
        for prefix in (host.SQUASH_PREFIX, host.SQUASH_COMMIT_PREFIX):
            host._zone_file(repo, prefix, zone).unlink(missing_ok=True)
    return host.Squash(answer["change_id"], commit, False)
