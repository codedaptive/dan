# remove_dead_stages: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# Its own file though only stage_admit uses it: it follows stage_alive and stage_holders in load order.
def remove_dead_stages(stages: Path) -> None:
    for path in stages.glob("*.json"):
        try:
            row = json.loads(path.read_text())
        except FileNotFoundError:
            continue                    # A stage may finish during the scan.
        if not stage_alive(row["pid"]):
            path.unlink(missing_ok=True)
