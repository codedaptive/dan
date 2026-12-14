"""_load_team: a manifest's v1 and codeteam2 Team objects, rebuilt when it changes."""
from codeteam2.program import open_team as Team
from codeteam2.program import v1


def _load_team(cache, path):
    """(v1 Team, codeteam2 Team or None), rebuilt when the manifest changes. codeteam2's Team creates team/v2/launch
    in its constructor, so it is built only once that folder exists; before that the team is on v1."""
    mtime = path.stat().st_mtime_ns
    entry = cache.teams.get(str(path))
    if not entry or entry["mtime"] != mtime:
        entry = cache.teams[str(path)] = {"mtime": mtime, "v1": v1.Team(path), "t2": None}
    if entry["t2"] is None and (entry["v1"].home / "v2" / "launch").is_dir():
        entry["t2"] = Team(path)
    return entry["v1"], entry["t2"]
