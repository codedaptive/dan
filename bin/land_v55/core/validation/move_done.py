# move_done: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# Its own file though only migrate_v54_steps uses it: move_backlog follows it in load order.
def move_done(path: Path, record: dict, step: str) -> None:
    if step not in record["done"]:
        record["done"].append(step)
        save_record(path, record)
