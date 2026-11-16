"""jj_withdraw: the zone's withdraw step, taking its squash back out of review (settled S-25), through codeteam_jj's
helpers, which bin/codeteam-land gives it as host.codeteam_jj."""

from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def jj_withdraw(repo, zone_folder, origin, zone, *, config, run=None, lock=None, keep=None) -> codeteam_jj.Squash:
    """Hand the squash's commit ID to `keep` (when given), then abandon the zone's squash out, move the work made since
    it onto origin, set the zone bookmark on that work or on origin when there is none, put the folder's @ on a new
    change and clear the S-2 record (settled S-25); raises FoldersOpen while another folder's working copy sits on the
    squash or its descendants, and Divergent (codeteam_jj's) when the squash's change has more than one visible commit,
    before `keep` and any write.

    `keep` runs once, after the checks and before any jj write, so the squash's commit is kept before it is abandoned;
    an error it raises propagates with nothing written and the S-2 record left in place.

    The returned Squash's `conflicted` is whether any commit of the moved work (`<origin>..<zone>`) is conflicted,
    not the squash's own state.
    """
    if not origin:
        raise ValueError("an origin revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    host.codeteam_jj._jj_dir(repo)
    host.codeteam_jj.require_version(zone_folder, config=config, run=run)
    with host.codeteam_jj.zit_lock(repo, zone, lock=lock):
        state = host.codeteam_jj._zone_file(repo, host.codeteam_jj.SQUASH_PREFIX, zone)
        squash_id = host.codeteam_jj._recorded(state)
        if not squash_id:
            raise host.codeteam_jj.JjError(f"zone {zone} has no squash to withdraw")
        place, commit = host.codeteam_jj._divergent._read_place(zone_folder, squash_id, origin, config, run,
                                                                 retry="squash-withdraw")
        # A squash already in origin is published, and origin is never rewritten (settled S-1).
        if place in ("gone", "published"):
            raise host.codeteam_jj.JjError(f"zone {zone} has no squash out to withdraw: {squash_id}")
        # Abandoning the squash rebases every descendant of it, so a folder on any of them would move under its agent.
        host.codeteam_jj._refuse_open_folders(zone_folder, f"{squash_id}::", zone, config, run)
        if keep is not None:
            keep(commit)
        if not host.codeteam_jj._log(zone_folder, f"{squash_id}..{zone}", host.codeteam_jj._LIST_COMMITS, config,
                                     run).strip():
            # jj deletes a bookmark on the commit it abandons, so with no work above the squash the zone goes back to
            # origin first; done before the abandon, a failed abandon leaves the squash out for a rerun to finish.
            host.codeteam_jj._jj(["bookmark", "set", zone, "-r", origin, "--allow-backwards"], zone_folder, config, run)
        # Plain abandon: its children move onto its parent without the squash's content (jj 0.47.1).
        host.codeteam_jj._jj(["abandon", squash_id], zone_folder, config, run)
        host.codeteam_jj._jj(["new", zone], zone_folder, config, run)
        conflicted = bool(host.codeteam_jj._log(zone_folder, f"{origin}..{zone}", 'if(conflict, commit_id ++ "\\n")',
                                                config, run).strip())
        # Cleared last: a record left by a failed step names a squash that either is still out (a rerun finishes the
        # job) or is abandoned, which already reads as no squash out.
        state.unlink(missing_ok=True)
        return host.codeteam_jj.Squash(squash_id, commit, conflicted)
