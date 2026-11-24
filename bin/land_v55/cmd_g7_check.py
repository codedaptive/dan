"""cmd_g7_check: G7's check over the folders a landing reaches, its failure put on the folder it names."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# A finding's place as compilers and tm print it: <path>:<line>, maybe followed by :<column>.
_PLACE = r"([^\s:]+):(\d+)"


def cmd_g7_check(team: Team, a: object) -> None:
    """Run the check once in the current folder over the distinct folders of a.folders (<zone>=<folder> each), with
    DIR the folder when there is only one, else ".": the pinned ZONE_CHECK_CMD with the folders as its arguments, in
    their order, or, when it is empty (a make-only team), `make --no-print-directory check`. Print its output, then on a
    non-zero exit one line `G7 check: fails in <folder> (<zone>, ...)` per folder an error's <path>:<line> falls in
    (the longest such folder), in a.folders' order, or, when none does, one line saying the failure is the batch's,
    naming every zone. Then, unless the output says "the check could not run:", the fix-forward requests
    (_fix_forward) for the errors in no reached folder, or for the failure when it names no place and no folder: no
    squash lies on those, so they do not fail the landing (SPEC v5.5 §8 step 3, Orc #14816). Last,
    `G7 check: wall time <s> s`. Exits with the check's exit code."""
    zones = {}
    for word in a.folders:
        zone, folder = word.split("=", 1)
        zones.setdefault(host.os.path.normpath(folder), []).append(zone)
    start = host.time.monotonic()
    # Run the command here rather than through `zone-tool check`, which keeps only the last 40 lines: the whole
    # output is kept so every finding can be put on its folder. The empty-command form is zone-tool's own make path.
    cmd = host.os.environ["ZONE_CHECK_CMD"]
    argv = ["sh", "-c", cmd + ' "$@"', "zone-check", *zones] if cmd else ["make", "--no-print-directory", "check"]
    r = host.subprocess.run(argv, env=dict(host.os.environ, DIR=next(iter(zones)) if len(zones) == 1 else "."),
                            stdout=host.subprocess.PIPE, stderr=host.subprocess.STDOUT, text=True)
    wall = host.time.monotonic() - start
    print(r.stdout, end="" if r.stdout.endswith("\n") or not r.stdout else "\n")
    if r.returncode:
        places = _error_places(r.stdout)
        hit = {_holder(path, list(zones)) for path, _ in places} - {None}
        failing = [folder for folder in zones if folder in hit]
        for folder in failing:
            print(f"G7 check: fails in {folder} ({', '.join(zones[folder])})")
        if not failing:
            every = dict.fromkeys(zone for owners in zones.values() for zone in owners)
            print(f"G7 check: the failure names no reached folder: it is the batch's ({', '.join(every)})")
        # A check that could not run says nothing about the code: there is nothing to fix forward, and the verdict
        # waits for the orchestrator (g7_commands' _CHECK_GUIDE). Otherwise the errors in no reached folder are fixed
        # forward even beside a reached folder's failure, which goes to land-verdict fail and names only its own.
        unreached = [place for place in places if _holder(place[0], list(zones)) is None]
        if "the check could not run:" not in r.stdout and (unreached or not failing):
            _fix_forward(team, unreached)
    print(f"G7 check: wall time {wall:.1f} s")
    host.sys.exit(r.returncode)


def _fix_forward(team: Team, places: list[tuple[str, str]]) -> None:
    """One REQUEST per fix-forward owner of the places' paths (fix_forward_owner: orc on a tie or no owner), in
    first-seen order, to its zone_coordinator, naming that owner's <path>:<line> places and that they are fixed
    forward; with no place at all, one REQUEST to orc's. One line per request."""
    by_owner: dict[str, list[str]] = {}
    for path, line in dict.fromkeys(places):
        by_owner.setdefault(host.fix_forward_owner(team, path), []).append(f"{path}:{line}")
    for owner, where in by_owner.items() or [("orc", [])]:
        named = f"{', '.join(where)} failed in G7's check" if where else "G7's check failed, naming no place,"
        team.notify(host.zone_coordinator(team, owner), "REQUEST",
                    f"{named} and no squash in the landing lies on it: nothing goes back for it; it is fixed forward "
                    "in this zone's next squash")
        print(f"G7 check: no squash lies on it: the batch lands through G8; zone/{owner} fixes it forward")


def _holder(path: str, folders: list[str]) -> str | None:
    """The longest of folders that is path itself or one of its parents ("." holds every path), else None."""
    holding = [folder for folder in folders if folder in (".", path) or path.startswith(folder + "/")]
    return max(holding, key=len) if holding else None


def _error_places(output: str) -> list[tuple[str, str]]:
    """The (path, line) of the <path>:<line> places that belong to errors, the path normalized (relative to the
    current folder when absolute): a line beginning "error" starts an error block and one beginning "warning" a
    warning block; places on an error block's lines count, and a line that itself begins with <path>:<line> (tm's
    `<path>:<line> Reason:` findings) is a finding of its own and counts."""
    places, in_error = [], False
    for text in output.splitlines():
        if text.startswith("error"):
            in_error = True
        elif text.startswith("warning"):
            in_error = False
        if not (in_error or host.re.match(_PLACE, text)):
            continue
        for path, line in host.re.findall(_PLACE, text):
            path = host.os.path.relpath(path) if host.os.path.isabs(path) else host.os.path.normpath(path)
            places.append((path, line))
    return places
