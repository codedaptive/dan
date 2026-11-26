"""_carried: the change IDs on a zone's carried list, seeding the list once from the zone's S-2 squash when it has
none, for codeteam_jj._carried."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _carried(repo, folder, zone, config, run) -> list[str]:
    """The zone's carried list. With no list file and an S-2 record, the list is seeded from the recorded squash's
    evolog (the change IDs of the originals its copies were made from, and its own), written even when empty so the
    seed runs once, and returned. With neither file: [], with no jj call and nothing written. The seed reads only the
    squash the S-2 record names; an earlier published squash is covered at join by _squashed_ancestors' walk of the
    zone's evolog, not by the seed. A squash withdrawn before the zone kept a list is in neither (withdraw gives it a
    new change ID, cutting its evolog link), so a folder that replays from one is recut."""
    record = host._zone_file(repo, host.CARRIED_PREFIX, zone)
    if record.is_file():
        return record.read_text().split()
    recorded = host._recorded(host._zone_file(repo, host.SQUASH_PREFIX, zone))
    if not recorded:
        return []
    # A zone squashed before it kept a carried list has that squash's originals in no list, and no later squash adds
    # them; jj records each copy's original as its predecessor, so the squash's evolog names them. change_id() lists
    # every visible commit of a divergent change; present() makes a gone one list nothing.
    squashes = host._log(folder, f"present(change_id({recorded}))", host._LIST_COMMITS, config, run).split()
    seeded = list(dict.fromkeys(change for squash in squashes for change in host._jj(
        ["evolog", "-r", squash, "--no-graph", "-T", 'commit.change_id() ++ "\\n"'], folder, config, run).stdout.split()))
    host._write_record(record, "".join(f"{change}\n" for change in seeded))
    return seeded
