"""_record_carried: add (change ID, commit ID) pairs to a zone's carried list, the originals its squashes and reworks
carried, for codeteam_jj._record_carried."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _record_carried(repo, folder, zone, listing, config, run):
    """Append each `<change id> <commit id>` line of `listing` (a log of the carried commits) to the zone's carried
    list unless that pair is already on it; every line already there stays, in order, change-ID-only lines included."""
    # Starts from _carried, so a list this creates holds the seed of a squash made before the zone kept one. The list
    # is never pruned: it holds one ~74-byte line per carried commit and a join reads it once as a set, so its growth
    # costs nothing that matters.
    listed = host._carried(repo, folder, zone, config, run)
    new = [pair for pair in dict.fromkeys(tuple(line.split()) for line in listing.splitlines()) if pair not in listed]
    if new:
        host._write_record(host._zone_file(repo, host.CARRIED_PREFIX, zone),
                           "".join(" ".join(filter(None, entry)) + "\n" for entry in [*listed, *new]))
