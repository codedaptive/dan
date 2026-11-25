# stage_admit: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
@contextmanager
def stage_admit(stage: str, name: str, qdir: Path | None = None,
                holds: tuple[str, list[str]] | None = None, team: str | None = None) -> Iterator[None]:
    """Admit a stage run, recording it in restart/stages/ for as long as it runs; a pending build-queue restart does
    not hold it (D584). Under the lock it first removes the records of processes that are no longer alive.
    holds=(team key, work orders): the run works in those work orders' trees and records, so it is refused while a
    live run of the same team holds any of them (Orc-Tessera #4090, D394: a second land of a work order mid Stage 2
    read the set's merge in its tree and was refused for another member's files).
    team (a team key, the same kind of value as holds[0]): recorded as the record's team with no hold check and no wos,
    so a run that holds nothing can still name its team (running_batch_wos reads it). When holds is also given,
    holds[0] is the team recorded."""
    with restart_lock(qdir if qdir is not None else buildq_dir()) as rdir:
        stages = rdir / "stages"
        stages.mkdir(exist_ok=True)
        remove_dead_stages(stages)
        row = {"stage": stage, "name": name, "pid": os.getpid(), "started": now()}
        if team:
            row["team"] = team
        if holds:
            for other in stage_holders(rdir, *holds):
                wo = next(w for w in holds[1] if w in other["wos"])
                die(f"{wo}: a land of it is already running (pid {other['pid']}, {other['stage']} {other['name']}, "
                    f"since {other['started']}). Its tree stays on that run's merge until it ends: wait for its result, "
                    f"or stop it with `kill -TERM {other['pid']}` (never -9), which puts the tree back on its branch.")
            row.update(team=holds[0], wos=list(holds[1]))
        path = stages / f"{os.getpid()}-{next(_stage_sequence)}.json"
        path.write_text(json.dumps(row) + "\n")
    # Admission protects the whole run; the flock protects only its check-and-write.
    try:
        yield
    finally:
        path.unlink(missing_ok=True)
