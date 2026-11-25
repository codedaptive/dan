# running_batch_wos: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def running_batch_wos(team_key: str) -> set[str]:
    """The work orders of team_key's integration batch running now: queue_batch admits it as a Stage 2 stage record
    named "integration step of a, b, c" (share/codeteam_queue_batch.py) with no wos key, so the members come from the
    name. The restart/stages folder is the machine's, shared by every team, so a record whose team (the manifest path,
    which stage_admit writes when given holds or team) is another team's does not count: the same work-order name may be
    running there. A record with no team key, which is every record queue_batch's admission writes today, counts for
    every team, as in stage_holders. Only a record whose process is alive counts; a
    record that vanished or cannot be read mid-write is skipped."""
    prefix = "integration step of "
    wos = set()
    for path in (buildq_dir().parent / "restart" / "stages").glob("*.json"):
        try:
            row = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        name = row.get("name") or ""
        if name.startswith(prefix) and row.get("team", team_key) == team_key and stage_alive(row["pid"]):
            wos.update(name[len(prefix):].split(", "))
    return wos
