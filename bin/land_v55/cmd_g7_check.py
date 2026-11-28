"""cmd_g7_check: G7's check over the folders a landing reaches, its errors put on their folders; sends no message."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# A finding's place as compilers and cctao print it: <path>:<line>, maybe followed by :<column>.
_PLACE = r"([^\s:]+):(\d+)"
# A place line that is itself a warning (`src/a.py:12:3: warning: unused`).
_WARNING_PLACE = _PLACE + r"(?::\d+)?:?\s*warning"


def cmd_g7_check(team: Team, a: object) -> None:
    """Run the check once in the current folder over the distinct folders of a.folders (<zone>=<folder> each), with
    DIR the folder when there is only one, else ".": the pinned ZONE_CHECK_CMD with the folders as its arguments, in
    their order, or, when it is empty (a make-only team), `make --no-print-directory check`. Print its output, then on a
    non-zero exit one line `G7 check: fails in <folder> (<zone>, ...)` per folder an error's <path>:<line> falls in
    (the longest such folder), in a.folders' order, or, when none does, one line saying the failure is the batch's,
    naming every zone. Last, `G7 check: wall time <s> s`. Sends no message: land-verdict fail attributes the errors
    and files any fix-forward. Exits with the check's exit code."""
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
        hit = {_holder(path, list(zones)) for path, _ in _error_places(r.stdout)} - {None}
        failing = [folder for folder in zones if folder in hit]
        for folder in failing:
            print(f"G7 check: fails in {folder} ({', '.join(zones[folder])})")
        if not failing:
            every = dict.fromkeys(zone for owners in zones.values() for zone in owners)
            print(f"G7 check: the failure names no reached folder: it is the batch's ({', '.join(every)})")
    print(f"G7 check: wall time {wall:.1f} s")
    host.sys.exit(r.returncode)


def _holder(path: str, folders: list[str]) -> str | None:
    """The longest of folders that is path itself or one of its parents ("." holds every path), else None."""
    holding = [folder for folder in folders if folder in (".", path) or path.startswith(folder + "/")]
    return max(holding, key=len) if holding else None


def _error_places(output: str) -> list[tuple[str, str]]:
    """The (path, line) of the <path>:<line> places that belong to errors, the path normalized (relative to the
    current folder when absolute): a line beginning "error" starts an error block and one beginning "warning" a
    warning block; places on an error block's lines count, and a line that itself begins with <path>:<line> (the
    `<path>:<line> Reason:` findings tool-check prints from cctao's report) is a finding of its own and counts,
    unless its text after the place (past an optional :<column> and `:`) begins `warning`: that line ends an error
    block and its places never count."""
    places, in_error = [], False
    for text in output.splitlines():
        warned = host.re.match(_WARNING_PLACE, text)
        # The warning test comes first: a place line such as `error_util.py:4:1: warning: ...` begins "error" too.
        if warned or text.startswith("warning"):
            in_error = False
        elif text.startswith("error"):
            in_error = True
        if warned or not (in_error or host.re.match(_PLACE, text)):
            continue
        for path, line in host.re.findall(_PLACE, text):
            path = host.os.path.relpath(path) if host.os.path.isabs(path) else host.os.path.normpath(path)
            places.append((path, line))
    return places
