"""squash: squash a zone's changes since origin into one new commit on origin, with jj from copies of the zone's
commits or under history "ccwuji" with ccwuji, for codeteam_jj.squash."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _refuse_squash_out(state, zone_folder, origin, zone, config, run):
    previous = host._squash_out(state, zone_folder, origin, config, run)
    if previous:
        raise host.JjError(f"zone {zone} already has a squash out: {previous}")


def _make_squash(zone_folder, origin, zone, message, config, run):
    squash_id = host._created(host._jj(["new", origin, "--no-edit", "-m", message], zone_folder, config, run))
    try:
        # The squash is built from copies, so no commit under an open request folder is rewritten.
        host._jj(["duplicate", f"{origin}..{zone}", "--onto", squash_id], zone_folder, config, run)
        # squash_id is made under the ZIT lock, so its descendants are exactly the copies. -u keeps the squash's own
        # message; without it jj opens the editor and fails (jj-trial-2.log:330-336).
        host._jj(["squash", "--from", f"{squash_id}+::", "--into", squash_id, "-u"], zone_folder, config, run)
    except host.JjError:
        host._jj(["abandon", f"{squash_id}::"], zone_folder, config, run)
        raise
    return squash_id


def squash(repo, zone_folder, origin, zone, message, *, config, run=None, lock=None) -> host.Squash:
    """Squash the zone's changes since origin into one new commit on origin and put the zone on it (SPEC v5.5 §7.1).

    The squash is made from copies of the zone's commits since origin. A request folder still open keeps the commits
    under its working copy as they are until it joins; the zone's commits that are no working copy's commit or
    ancestor of one are abandoned once the zone is on the squash.

    Both paths write the zone's S-2 record and its commit record (codeteam_jj_record_commit) for the squash made; the
    jj path also appends the originals' change and commit IDs to the zone's carried list (codeteam_jj_record_carried).

    Under history "ccwuji", `ccwuji squash` makes the squash from the zone's configured origin and leaves the zone where
    it is; zone_folder and origin are used only when it refuses with a conflict only on receipt files, which is settled
    on the zone as origin holds them and the squash made again (codeteam_jj_ccwuji_squash_settled). Both records are
    written from ccwuji's answer, and ccwuji's refusal (with a failed settle step named after it), or its answer that
    the zone has nothing to squash, raises JjError with neither record written."""
    if not origin:
        raise ValueError("an origin revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    if not message:
        raise ValueError("a squash message is required")
    if host.history() == "ccwuji":
        return _ccwuji_squash(repo, zone_folder, origin, zone, message, config, run, lock)
    host._jj_dir(repo)
    host.require_version(zone_folder, config=config, run=run)
    state = host._zone_file(repo, host.SQUASH_PREFIX, zone)
    with host.zit_lock(repo, zone, lock=lock):
        _refuse_squash_out(state, zone_folder, origin, zone, config, run)
        if not host._log(zone_folder, f"{origin}..{zone}", host._LIST_COMMITS, config, run).strip():
            raise host.JjError(f"zone {zone} has nothing to squash since {origin}")
        # The zone's tip before it moves names the originals to abandon afterwards.
        tip = host._log(zone_folder, zone, host._LIST_COMMITS, config, run).strip()
        squash_id = _make_squash(zone_folder, origin, zone, message, config, run)
        made = host._read_squash(zone_folder, squash_id, config, run)
        # The zone has not moved yet, so this range is still the originals the copies were made from. Written before
        # the S-2 record and the abandon, so no squash is ever out with its originals unlisted.
        host._record_carried(repo, zone_folder, zone, host._log(
            zone_folder, f"{origin}..{zone}", 'change_id ++ " " ++ commit_id ++ "\\n"', config, run), config, run)
        # The full change ID: a short one can become ambiguous as the repository grows.
        state.write_text(made.change_id + "\n")
        host._record_commit(repo, zone, made.change_id, made.commit_id)
        # The records are written before the zone moves onto the squash, so no failure after them can leave the
        # zone on an unrecorded squash; the steps below do not rewrite the squash, so the IDs read above stay valid.
        # The squash sits beside the zone's commits, not after them, so the bookmark moves sideways.
        host._jj(["bookmark", "set", zone, "-r", squash_id, "--allow-backwards"], zone_folder, config, run)
        host._jj(["new", squash_id], zone_folder, config, run)
        # With the zone folder on the squash, an original still under any working copy (an open request folder's or
        # another workspace's) stays. --retain-bookmarks moves a bookmark on an abandoned original to its parent,
        # since a request's bookmark is not the squash's to delete.
        host._jj(["abandon", "--retain-bookmarks", f"({origin}..{tip}) ~ ::working_copies()"], zone_folder, config,
                 run)
        return made


def _ccwuji_squash(repo, zone_folder, origin, zone, message, config, run, lock):
    with host.zit_lock(repo, zone, lock=lock):
        # ccwuji names a zone without the "zone/" its branch carries. The message is one argv item, so a text starting
        # with "-" is never read as a flag.
        answer = host._ccwuji_squash_settled(repo, zone_folder, origin,
                                             ["squash", zone.removeprefix("zone/"), f"--message={message}"], config, run)
        if answer["outcome"] == "nothing-to-squash":
            # ccwuji squashes from the zone's configured origin, so the origin argument is not named here.
            raise host.JjError(f"zone {zone} has nothing to squash since its origin")
        host._zone_file(repo, host.SQUASH_PREFIX, zone).write_text(answer["change_id"] + "\n")
        host._record_commit(repo, zone, answer["change_id"], answer["commit"])
    # A conflicted ccwuji squash is refused and moves no ref (one only on receipt files is settled first), so a zone
    # branch never holds a conflict and neither does its squash.
    return host.Squash(answer["change_id"], answer["commit"], False)
