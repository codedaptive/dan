"""drop_zone_copy: abandon the zone's copy of a divergent squash change whose other copy origin holds, for
codeteam_jj.drop_zone_copy."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def drop_zone_copy(repo, origin, zone_folder, zone, squash_id, *, config, run=None) -> str:
    """Drop the zone's copy of the squash's divergent change once origin holds the other: rebase the zone copy's
    children (the zone's work above it and the zone folder's @) onto origin's copy, set the zone bookmark to origin's
    copy when it sat on the zone copy itself, and abandon the zone copy. Returns origin's copy's commit ID.

    The change must have exactly two visible commits, one in origin (published) and one not; once origin holds a copy
    the squash is published and has no approval to keep, so none is asked for. Before any write it raises, changing
    nothing: JjError when the change is not divergent, when the two copies change different files (`jj interdiff
    --name-only` is not empty; a description alone may differ), when a working copy (the zone folder's own @
    included) is the zone copy, or when the zone bookmark is neither on the zone copy nor above it; Divergent with
    the wait hint for any other divergent change; FoldersOpen while another folder's working copy sits on the zone
    copy or its descendants. After the writes it raises JjError if the zone bookmark no longer resolves to one commit
    (`jj op revert` undoes the drop).

    It takes no lock: its caller holds the zone's ZIT lock. Land's `codeteam-land drop-zone-copy` verb calls it.
    It is jj-only: under history "ccwuji" it raises JjError, since ccwuji keeps a squash as a ref and has no divergent
    change to drop."""
    if not origin:
        raise ValueError("an origin revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    if host.history() == "ccwuji":
        raise host.JjError("drop_zone_copy is jj-only: under history \"ccwuji\" a squash has no divergent copies")
    host._jj_dir(repo)
    host.require_version(zone_folder, config=config, run=run)
    # origin is read once, so the place read and the writes below see the same commit.
    pinned = host._log(zone_folder, origin, host._LIST_COMMITS, config, run).split()
    if len(pinned) != 1:
        raise host.JjError(f"origin {origin} is not one commit: {pinned}")
    main_copy, zone_copy = _copies(zone_folder, squash_id, pinned[0], config, run)
    # --name-only lists the files whose changes differ; the full interdiff also shows a changed description.
    if host._jj(["interdiff", "--from", main_copy, "--to", zone_copy, "--name-only"], zone_folder, config,
                run).stdout.strip():
        raise host.JjError(f"change {squash_id}'s zone copy {zone_copy} differs from {origin}'s copy {main_copy}: "
                           "nothing dropped")
    host._refuse_open_folders(zone_folder, f"{zone_copy}::", zone, config, run)
    # _refuse_open_folders leaves out the zone folder's own @; abandoning a working copy would rewrite that folder.
    if host._log(zone_folder, f"{zone_copy} & working_copies()", host._LIST_COMMITS, config, run).strip():
        raise host.JjError(f"the zone copy {zone_copy} is a folder's working copy: nothing dropped")
    at = host._log(zone_folder, f"{zone} & {zone_copy}::", host._LIST_COMMITS, config, run).split()
    if not at:
        where = ", ".join(host._log(zone_folder, zone, host._LIST_COMMITS, config, run).split())
        raise host.JjError(f"zone {zone} is at {where}, not on or above the copy {zone_copy}: nothing dropped")
    # jj abandon deletes a bookmark on the abandoned commit and moves the copy's children onto its parent, the old
    # base; so the children move onto main's copy first (an empty interdiff keeps their content), and a bookmark on
    # the copy itself is set to main's copy. A bookmark above the copy moves with its commit.
    if host._log(zone_folder, f"children({zone_copy})", host._LIST_COMMITS, config, run).strip():
        host._jj(["rebase", "-s", f"children({zone_copy})", "-o", main_copy], zone_folder, config, run)
    if at == [zone_copy]:
        host._jj(["bookmark", "set", zone, "-r", main_copy, "--allow-backwards"], zone_folder, config, run)
    host._jj(["abandon", zone_copy], zone_folder, config, run)
    if len(host._log(zone_folder, f"present({zone})", host._LIST_COMMITS, config, run).split()) != 1:
        raise host.JjError(f"zone {zone}'s bookmark was lost dropping {zone_copy}; jj op revert undoes the drop")
    return main_copy


def _copies(zone_folder, squash_id, origin, config, run):
    # Returns (main copy, zone copy): of exactly two copies, the one origin holds and the other. Any other divergent
    # change raises Divergent naming no copy, the hint to wait for the publish.
    places = host._divergent._places(zone_folder, squash_id, origin, config, run)
    if len(places) < 2:
        raise host.JjError(f"change {squash_id} is not divergent: nothing to drop")
    published = [commit for commit, place in places if place == "published"]
    if len(places) != 2 or len(published) != 1:
        raise host.Divergent(squash_id, [commit for commit, _ in places], safe=None)
    return published[0], next(commit for commit, place in places if place != "published")
