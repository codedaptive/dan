"""cmd_g7_check: G7's check over the folders a landing reaches, its failure put on the folder it names."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# A finding's place as compilers and tm print it: <path>:<line>, maybe followed by :<column>.
_PLACE = r"([^\s:]+):\d+"


def cmd_g7_check(team: Team, a: object) -> None:
    """Run the check once in the current folder over the distinct folders of a.folders (<zone>=<folder> each), with
    DIR the folder when there is only one, else ".": the pinned ZONE_CHECK_CMD with the folders as its arguments, in
    their order, or, when it is empty (a make-only team), `make --no-print-directory check`. Print its output, then on a
    non-zero exit one line `G7 check: fails in <folder> (<zone>, ...)` per folder an error's <path>:<line> falls in
    (the longest such folder), in a.folders' order, or, when none does, one line saying the failure is the batch's,
    naming every zone; then `G7 check: wall time <s> s`. Exits with the check's exit code."""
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
        failing = _failing_folders(r.stdout, list(zones))
        for folder in failing:
            print(f"G7 check: fails in {folder} ({', '.join(zones[folder])})")
        if not failing:
            every = dict.fromkeys(zone for owners in zones.values() for zone in owners)
            print(f"G7 check: the failure names no reached folder: it is the batch's ({', '.join(every)})")
    print(f"G7 check: wall time {wall:.1f} s")
    host.sys.exit(r.returncode)


def _failing_folders(output: str, folders: list[str]) -> list[str]:
    """The folders, in their order, that some error's <path>:<line> in output falls in; a path falls in the longest
    folder that is the path itself or one of its parents (normalized; "." holds every path)."""
    hit = set()
    for path in _error_places(output):
        path = host.os.path.relpath(path) if host.os.path.isabs(path) else host.os.path.normpath(path)
        holding = [folder for folder in folders if folder in (".", path) or path.startswith(folder + "/")]
        if holding:
            hit.add(max(holding, key=len))
    return [folder for folder in folders if folder in hit]


def _error_places(output: str) -> list[str]:
    """The paths of the <path>:<line> places that belong to errors: a line beginning "error" starts an error block
    and one beginning "warning" a warning block; places on an error block's lines count, and a line that itself
    begins with <path>:<line> (tm's `<path>:<line> Reason:` findings) is a finding of its own and counts."""
    places, in_error = [], False
    for line in output.splitlines():
        if line.startswith("error"):
            in_error = True
        elif line.startswith("warning"):
            in_error = False
        if in_error or host.re.match(_PLACE, line):
            places.extend(host.re.findall(_PLACE, line))
    return places
