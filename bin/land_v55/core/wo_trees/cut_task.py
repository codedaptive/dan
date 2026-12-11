# cut_task: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cut_task(team: Team, wo: str, goal: str | None, done: str | None) -> tuple[str, str, bool]:
    """The goal and done a [land] v55 cut keeps in its record (SPEC v5.5 §4 step 1), and whether the live record
    already holds both, so the cut is the same request cut again. A value given (not blank) is kept exactly as given;
    a missing or blank one comes from the request's earlier record (the live one, else the <wo>.retired.json a join
    leaves, read only when needed), and only when that record holds both. One that neither gives refuses the
    cut, naming each missing flag, before anything is made."""
    def filled(value):
        return bool(value and value.strip())

    live = team.wo_file(wo)
    rec = json.loads(live.read_text()) if live.exists() else {}
    recut = filled(rec.get("goal")) and filled(rec.get("done"))
    given = {"goal": goal, "done": done}
    if not live.exists() and not all(map(filled, given.values())):
        retired = live.with_suffix(".retired.json")
        rec = json.loads(retired.read_text()) if retired.exists() else {}
    earlier = rec if filled(rec.get("goal")) and filled(rec.get("done")) else {}
    kept = {key: value if filled(value) else earlier.get(key) for key, value in given.items()}
    missing = [f"--{key}" for key, value in kept.items() if not filled(value)]
    if missing:
        die(f"wo-cut {wo}: missing {' and '.join(missing)}: a request is cut with its goal and how to tell it is done")
    return kept["goal"], kept["done"], recut
