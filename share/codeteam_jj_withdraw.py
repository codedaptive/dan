"""codeteam_jj.withdraw: take a zone's squash back out of review (settled S-25); loaded and bound by codeteam_jj.py."""

from __future__ import annotations

lib: object  # share/codeteam_jj.py's namespace, set before this file runs


def withdraw(repo, zone_folder, origin, zone, *, config, run=None, lock=None) -> lib.Squash:
    """Abandon the zone's squash out, move the work made since it onto origin, set the zone bookmark on that work or
    on origin when there is none, put the folder's @ on a new change and clear the S-2 record (settled S-25); raises
    FoldersOpen while another folder's working copy sits on the squash or its descendants.

    The returned Squash's `conflicted` is whether any commit of the moved work (`<origin>..<zone>`) is conflicted,
    not the squash's own state.
    """
    if not origin:
        raise ValueError("an origin revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    lib._jj_dir(repo)
    lib.require_version(zone_folder, config=config, run=run)
    with lib.zit_lock(repo, zone, lock=lock):
        state = lib._zone_file(repo, lib.SQUASH_PREFIX, zone)
        squash_id = lib._recorded(state)
        if not squash_id:
            raise lib.JjError(f"zone {zone} has no squash to withdraw")
        # A squash already in origin is published, and origin is never rewritten (settled S-1).
        line = lib._log(zone_folder, f"present({squash_id}) ~ ::{origin}", 'change_id ++ " " ++ commit_id ++ "\\n"',
                        config, run)
        if not line.strip():
            raise lib.JjError(f"zone {zone} has no squash out to withdraw: {squash_id}")
        fields = line.split()
        if len(fields) != 2:
            raise lib.JjError(f"cannot read the squash ID from {line!r}")
        # Abandoning the squash rebases every descendant of it, so a folder on any of them would move under its agent.
        lib._refuse_open_folders(zone_folder, f"{squash_id}::", zone, config, run)
        if not lib._log(zone_folder, f"{squash_id}..{zone}", lib._LIST_COMMITS, config, run).strip():
            # jj deletes a bookmark on the commit it abandons, so with no work above the squash the zone goes back to
            # origin first; done before the abandon, a failed abandon leaves the squash out for a rerun to finish.
            lib._jj(["bookmark", "set", zone, "-r", origin, "--allow-backwards"], zone_folder, config, run)
        # Plain abandon: its children move onto its parent without the squash's content (jj 0.47.1).
        lib._jj(["abandon", squash_id], zone_folder, config, run)
        lib._jj(["new", zone], zone_folder, config, run)
        conflicted = bool(lib._log(zone_folder, f"{origin}..{zone}", 'if(conflict, commit_id ++ "\\n")',
                                   config, run).strip())
        # Cleared last: a record left by a failed step names a squash that either is still out (a rerun finishes the
        # job) or is abandoned, which already reads as no squash out.
        state.unlink(missing_ok=True)
        return lib.Squash(fields[0], fields[1], conflicted)
