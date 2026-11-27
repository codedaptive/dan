"""_carried: the entries of a zone's carried list, seeding the list once from the zone's S-2 squash when it has none,
for codeteam_jj._carried."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _carried(repo, folder, zone, config, run) -> list[tuple[str, str | None]]:
    """The zone's carried list in file order, as (change ID, commit ID) pairs, one per `<change id> <commit id>` line;
    a line holding only a change ID (a list written before commit IDs were recorded) gives (change ID, None), and any
    other line raises JjError naming the list file. With no list file and an S-2 record, the list is seeded from the
    recorded squash's evolog (the commits of the originals its copies were made from, of the copies and its own),
    written even when empty so the seed runs once, and returned. With neither file: [], with no jj call and nothing
    written. The seed reads only the squash the S-2 record names; an earlier published squash is covered at join by
    _squashed_ancestors' walk of the zone's evolog, not by the seed. A squash withdrawn before the zone kept a list,
    or recorded only in change-ID-only lines, is matched by no commit ID on it: its originals are dropped only while
    the walk finds them, and a folder holding them otherwise replays them."""
    record = host._zone_file(repo, host.CARRIED_PREFIX, zone)
    if record.is_file():
        return [_entry(line, record) for line in record.read_text().splitlines()]
    recorded = host._recorded(host._zone_file(repo, host.SQUASH_PREFIX, zone))
    if not recorded:
        return []
    # A zone squashed before it kept a carried list has that squash's originals in no list, and no later squash adds
    # them; jj records each copy's original as its predecessor, so the squash's evolog names them. change_id() lists
    # every visible commit of a divergent change; present() makes a gone one list nothing.
    squashes = host._log(folder, f"present(change_id({recorded}))", host._LIST_COMMITS, config, run).split()
    seeded = list(dict.fromkeys(_entry(line, record) for squash in squashes for line in host._jj(
        ["evolog", "-r", squash, "--no-graph", "-T", 'commit.change_id() ++ " " ++ commit.commit_id() ++ "\\n"'],
        folder, config, run).stdout.splitlines()))
    host._write_record(record, "".join(f"{change} {commit}\n" for change, commit in seeded))
    return seeded


def _entry(line, record):
    match line.split():
        case [change, commit]:
            return change, commit
        case [change]:
            return change, None
    raise host.JjError(f"carried list {record} has an unreadable line: {line!r}")
