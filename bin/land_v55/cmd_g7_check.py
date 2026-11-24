"""cmd_g7_check: G7's one check over the folders a landing reaches, its failure put on the folder it names."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# A finding's place as compilers and tm print it: <path>:<line>, maybe followed by :<column>.
_PLACE = r"([^\s:]+):\d+"


def cmd_g7_check(team: Team, a: object) -> None:
    """Run `zone-tool check .` in the current folder with CODETEAM_OWNS set to the folders of a.folders
    (<zone>=<folder> each), so one check covers them all; print its output, then on a non-zero exit one line
    `G7 check: fails in <folder> (<zone>, ...)` per folder a <path>:<line> in the output falls in (the longest such
    folder), in a.folders' order, or, when none does, one line saying the failure is the batch's, naming every zone;
    then `G7 check: wall time <s> s`. Exits with zone-tool's exit code."""
    zones = {}
    for word in a.folders:
        zone, folder = word.split("=", 1)
        zones.setdefault(host.os.path.normpath(folder), []).append(zone)
    start = host.time.monotonic()
    r = host.subprocess.run([str(host.HERE / "zone-tool"), "check", "."],
                            env=dict(host.os.environ, CODETEAM_OWNS=":".join(zones)),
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
    """The folders, in their order, that some <path>:<line> in output falls in; a path falls in the longest folder
    that is the path itself or one of its parents (normalized; "." holds every path)."""
    hit = set()
    for path in host.re.findall(_PLACE, output):
        path = host.os.path.relpath(path) if host.os.path.isabs(path) else host.os.path.normpath(path)
        holding = [folder for folder in folders if folder in (".", path) or path.startswith(folder + "/")]
        if holding:
            hit.add(max(holding, key=len))
    return [folder for folder in folders if folder in hit]
