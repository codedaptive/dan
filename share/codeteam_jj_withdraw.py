"""withdraw: take a zone's squash back out of review (settled S-25), with jj or under history "ccwuji" with ccwuji, for
codeteam_jj.withdraw."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def withdraw(repo, zone_folder, origin, zone, *, config, run=None, lock=None, keep=None) -> host.Squash:
    """Hand the squash's commit ID to `keep` (when given), then retire the squash's change ID by giving its commit a
    new one, so the squash is no longer out while its content, the zone bookmark and every descendant stay; put the
    folder's @ on a new change and clear the S-2 record and the commit record, leaving the carried list, whose
    originals a later join still drops by their recorded commit IDs or, for a change-ID-only line, by the walk
    (settled S-25). Raises FoldersOpen while another folder's working copy sits on the squash or its descendants,
    and Divergent when the squash's change has more than one visible commit, before `keep` and any write. The
    returned Squash's `conflicted` is whether any commit of `<origin>..<zone>`, the squash included, is
    conflicted.

    `keep` runs once, after the checks and before any write, so the squash's commit is kept before it is rewritten;
    an error it raises propagates with nothing written and the squash left in place.

    Under history "ccwuji" the squash is the commit at refs/wuji/squash/<name>, where <name> is the zone without its
    zone/ prefix, and `ccwuji withdraw` deletes that ref and moves no other; once it succeeds both records are cleared,
    zone_folder and origin are not used, and the returned Squash is never conflicted."""
    if not origin:
        raise ValueError("an origin revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    if host.history() == "ccwuji":
        return _ccwuji_withdraw(repo, zone, config, run, lock, keep)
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
        # metaedit rewrites the squash and so rebases every descendant of it; a folder on any of them would move under
        # its agent.
        host._refuse_open_folders(zone_folder, f"{squash_id}::", zone, config, run)
        if keep is not None:
            keep(commit)
        # A new change ID for the squash's commit: the squash's change is no longer out, while its content, the zone
        # bookmark and every descendant stay (jj 0.47.1).
        host._jj(["metaedit", "--update-change-id", squash_id], zone_folder, config, run)
        host._jj(["new", zone], zone_folder, config, run)
        conflicted = bool(host._log(zone_folder, f"{origin}..{zone}", 'if(conflict, commit_id ++ "\\n")',
                                    config, run).strip())
        # Cleared last, both records: a record left by a failed step names a squash that either is still out (a rerun
        # finishes the job) or has a new change ID, which already reads as no squash out. The carried list stays.
        state.unlink(missing_ok=True)
        host._zone_file(repo, host.SQUASH_COMMIT_PREFIX, zone).unlink(missing_ok=True)
        return host.Squash(squash_id, commit, conflicted)


def _ccwuji_withdraw(repo, zone, config, run, lock, keep):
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
