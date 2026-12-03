"""Divergent: the error for a squash whose change has more than one visible commit, and the reads of where a squash
sits against origin (published, current, behind or gone) that raise it, for codeteam_jj's rework, zone moves and
drop_zone_copy and land_v55's withdraw. codeteam_jj's current_commit (for fix_folder) raises Divergent too.

Divergent names a copy safe to drop only when there are exactly two copies, exactly one of them in origin
(published), and the approval points at that published commit; the other copy is then the zone's copy, to drop with
`codeteam-land <manifest> drop-zone-copy <zone> <change id>` once its interdiff against the published copy is empty. With no approval, or in
every other case, it names none and its message says to abandon neither copy and wait for the squash to publish."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


class Divergent(host.JjError):
    def __init__(self, change_id, commits, retry="squash", safe=None):
        self.change_id = change_id
        self.commits = tuple(commits)
        # The command to run again once the change is whole: codeteam-land squash for rework and the zone moves,
        # squash-withdraw for withdraw, fix-folder for current_commit's default.
        self.retry = retry
        # The commit ID safe to drop, or None when every copy may be held (by origin, an approval or a landing).
        self.safe = safe
        if safe is None:
            hint = ("abandon neither copy (one may be approved or under a landing); wait for the squash to publish, "
                    f"then run {retry} again")
        else:
            published = ", ".join(commit for commit in self.commits if commit != safe)
            hint = (f"{published} is published and {safe} is the zone's copy, safe to drop once "
                    f"`jj interdiff --name-only --from {published} --to {safe}` is empty: drop it with "
                    f"`codeteam-land <manifest> drop-zone-copy <zone> {change_id}`, which moves the zone bookmark and the work above it onto {published} first, "
                    f"then run {retry} again")
        super().__init__(f"change {change_id} is divergent: commits {', '.join(self.commits)}; nothing moved: {hint}")


_PLACES = ("published", "current", "behind")


def _squash_place(squash_id, output, retry="squash", approved=None) -> tuple[str, str | None]:
    # No line: the change is gone; more than one: jj sees the change as divergent, and any write to it would fail or
    # pick one of them. approved is the commit an approval points at, or None.
    places = _parse_places(output)
    if len(places) > 1:
        raise Divergent(squash_id, [commit for commit, _ in places], retry, safe=_safe_copy(places, approved))
    if not places:
        return "gone", None
    return places[0][1], places[0][0]


def _parse_places(output) -> list[tuple[str, str]]:
    # Each line is one visible commit of the squash's change: "<commit> <place>".
    places = []
    for line in filter(str.strip, output.splitlines()):
        fields = line.split()
        if len(fields) != 2 or fields[1] not in _PLACES:
            raise host.JjError(f"cannot read the squash's place from {line!r}")
        places.append((fields[0], fields[1]))
    return places


def _safe_copy(places, approved):
    # The copy safe to drop: of exactly two, the one not in origin, when the other is and holds the approval. Origin
    # is never rolled back (SPEC-branch-flow-v5.5:109); with no approval, no copy published, or more than two, either
    # copy may be the one an approval or a landing points at.
    published = [commit for commit, place in places if place == "published"]
    if len(places) != 2 or len(published) != 1 or approved is None or approved != published[0]:
        return None
    return next(commit for commit, place in places if place != "published")


def _place_log(zone_folder, squash_id, origin, config, run) -> str:
    # Where each commit of the squash's change sits against origin: in it (published), on it (current), or on an
    # older base origin has moved past (behind). change_id() matches every visible commit, where a bare change ID
    # fails on a divergent one without naming them.
    return host._log(zone_folder, f"change_id({squash_id})",
                     f'commit_id ++ " " ++ if(self.contained_in("::{origin}"), "published", '
                     f'if(self.contained_in("{origin}::"), "current", "behind")) ++ "\\n"', config, run)


def _places(zone_folder, squash_id, origin, config, run) -> list[tuple[str, str]]:
    # The (commit, place) of every visible commit of the squash's change, divergent or not.
    return _parse_places(_place_log(zone_folder, squash_id, origin, config, run))


def _read_place(zone_folder, squash_id, origin, config, run, *, retry="squash", approved=None):
    return _squash_place(squash_id, _place_log(zone_folder, squash_id, origin, config, run), retry, approved)


def _refuse_unplaced(zone_folder, squash_id, origin, zone, config, run):
    # Only a squash whose one commit sits on origin is reworked. One already in origin is published: rewriting it
    # would move the base with it, and origin is never rolled back (SPEC-branch-flow-v5.5:109). One behind origin
    # would be folded onto the old base, and with a view of the repository older than the zone's move jj would leave
    # the change with two visible commits.
    # A divergent change raises Divergent from the read.
    place, commit = _read_place(zone_folder, squash_id, origin, config, run)
    if place in ("gone", "published"):
        raise host.JjError(f"zone {zone} has no squash out to rework: {squash_id}")
    if place == "behind":
        # Request folders open on the squash hold the zone's move back, so they are reported first, as FoldersOpen:
        # the caller waits for them to join rather than retrying a move that cannot happen yet.
        host._refuse_open_folders(zone_folder, f"{squash_id}::", zone, config, run)
        raise host.JjError(f"zone {zone}'s squash {squash_id} is at {commit}, not on {origin}: {origin} has moved "
                           f"and the zone has not been moved onto it yet; nothing moved: run squash again once the "
                           f"zone is on {origin} (codeteam-land moves it after a publish, or at the next queue-run "
                           "pass once its request folders have joined)")


def _rework_folds(zone_folder, squash_id, origin, zone, message, config, run) -> bool:
    # rework's checks before any write: the squash is on origin (_refuse_unplaced), and there is something to fold
    # or a message to set. Returns whether the zone has commits to fold into the squash.
    _refuse_unplaced(zone_folder, squash_id, origin, zone, config, run)
    # With nothing to fold jj prints "Nothing changed." and exits 0 (jj-land-publish-hand1.log:190-192), so ask first.
    # A new message alone is still a rework, so only nothing to fold and no message is refused.
    folds = bool(host._log(zone_folder, f"{squash_id}..{zone}", host._LIST_COMMITS, config, run).strip())
    if not folds and message is None:
        raise host.JjError(f"zone {zone} has nothing to fold into {squash_id}")
    return folds
