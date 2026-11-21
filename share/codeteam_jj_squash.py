"""squash: squash a zone's changes since origin into one new commit on origin, for codeteam_jj.squash."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _refuse_squash_out(state, zone_folder, origin, zone, config, run):
    previous = host._squash_out(state, zone_folder, origin, config, run)
    if previous:
        raise host.JjError(f"zone {zone} already has a squash out: {previous}")


def _make_squash(zone_folder, origin, zone, message, config, run):
    squash_id = host._created(host._jj(["new", origin, "--no-edit", "-m", message], zone_folder, config, run))
    try:
        # -u keeps the squash's own message; without it jj opens the editor and fails (jj-trial-2.log:330-336).
        host._jj(["squash", "--from", f"{origin}..{zone}", "--into", squash_id, "-u"], zone_folder, config, run)
    except host.JjError:
        host._jj(["abandon", squash_id], zone_folder, config, run)
        raise
    return squash_id


def squash(repo, zone_folder, origin, zone, message, *, config, run=None, lock=None) -> host.Squash:
    """Squash the zone's changes since origin into one new commit on origin and put the zone on it (SPEC v5.5 §7.1); raises FoldersOpen while another folder's working copy sits on the commits it would rewrite."""
    if not origin:
        raise ValueError("an origin revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    if not message:
        raise ValueError("a squash message is required")
    host._jj_dir(repo)
    host.require_version(zone_folder, config=config, run=run)
    state = host._zone_file(repo, host.SQUASH_PREFIX, zone)
    with host.zit_lock(repo, zone, lock=lock):
        _refuse_squash_out(state, zone_folder, origin, zone, config, run)
        if not host._log(zone_folder, f"{origin}..{zone}", host._LIST_COMMITS, config, run).strip():
            raise host.JjError(f"zone {zone} has nothing to squash since {origin}")
        host._refuse_open_folders(zone_folder, f"roots({origin}..{zone})::", zone, config, run)
        squash_id = _make_squash(zone_folder, origin, zone, message, config, run)
        made = host._read_squash(zone_folder, squash_id, config, run)
        # The full change ID: a short one can become ambiguous as the repository grows.
        state.write_text(made.change_id + "\n")
        # The S-2 record is written before the zone moves onto the squash, so no failure after it can leave the
        # zone on an unrecorded squash; bookmark set and new do not rewrite the squash, so the IDs read above stay valid.
        host._jj(["bookmark", "set", zone, "-r", squash_id], zone_folder, config, run)
        host._jj(["new", squash_id], zone_folder, config, run)
        return made
