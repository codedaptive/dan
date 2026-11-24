# running_batch_wos: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def running_batch_wos() -> set[str]:
    """The work orders of the integration batch running now: queue_batch admits it as a Stage 2 stage record named
    "integration step of a, b, c" (share/codeteam_queue_batch.py) with no wos key, so the members come from the name.
    Only a record whose process is alive counts; a record that vanished or cannot be read mid-write is skipped."""
    prefix = "integration step of "
    wos = set()
    for path in (buildq_dir().parent / "restart" / "stages").glob("*.json"):
        try:
            row = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        name = row.get("name") or ""
        if name.startswith(prefix) and stage_alive(row["pid"]):
            wos.update(name[len(prefix):].split(", "))
    return wos
