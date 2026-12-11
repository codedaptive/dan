# move_done: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def move_done(path: Path, record: dict, step: str) -> None:
    if step not in record["done"]:
        record["done"].append(step)
        save_record(path, record)
