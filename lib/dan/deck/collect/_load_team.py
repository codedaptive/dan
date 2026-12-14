"""_load_team: a manifest's v1 and codeteam2 Team objects, rebuilt when it changes."""


def _load_team(ports, cache, path):
    """(v1 Team, codeteam2 Team or None), rebuilt when the manifest changes. codeteam2's Team creates team/v2/launch
    in its constructor, so it is built only once that folder exists; before that the team is on v1."""
    mtime = ports.files.info(path).mtime_ns
    entry = cache.teams.get(str(path))
    if not entry or entry["mtime"] != mtime:
        entry = cache.teams[str(path)] = {"mtime": mtime, "v1": ports.manifest(path), "t2": None}
    if entry["t2"] is None and ports.files.is_dir(entry["v1"].home / "v2" / "launch"):
        entry["t2"] = ports.open_team(path)
    return entry["v1"], entry["t2"]
