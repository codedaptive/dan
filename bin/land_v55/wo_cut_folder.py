from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def wo_cut_folder(team: Team, zone: str, wo: str, paths: list[str] | None,
                  partners: list[str] | None = None, goal: str | None = None, done: str | None = None) -> Path:
    """A request folder from the zone's folder, and its record. It starts with an APFS clone (clonefile) of whichever
    of the zone folder's DerivedData and cargo-target exist, so that build output takes no new space until written;
    where the volume cannot clone, it starts without them. After a clone, the files unchanged from the zone folder take
    its mtimes, so, where the zone folder's build is current, the cloned build output is no longer older than them
    (slow#31 cause 2); other causes can still rebuild crates. No index at creation (the index is seeded lazily:
    SPEC §3); the manifest's [land] prepare runs in it. The record also keeps cut_paths, the paths as given (None: the
    whole zone), beside its expanded paths (zone_folder_paths', which on a ccjin team also hold the covers of the
    checks they fall under, read from ccjin in the zone folder), so a widen re-expands them; the folder is added with
    them. With partners (ZONE or ZONE/REQUEST words, SPEC v5.5 §17 step 2) the folder sits on a merge of the zone's tip
    with each partner's side, and the record keeps the words as given under "partners"; a partner ccwuji refuses for a
    conflict raises JjError and makes no folder. Any exception from the add that leaves no folder puts the record back
    as it was before the cut, byte for byte and whole (_put_back), or leaves none, and is raised again.
    A goal and a done given are kept, as given, under "goal" and "done" (SPEC v5.5 §4 step 1). A ZONE/REQUEST word
    reaches ccwuji as ZONE/rwt-REQUEST (wuji_partner). The zone folder's add or widen and the request folder's add are
    each refused at once while ccwuji's folders lock is held, and after ccwuji's own ~10 s wait while its op-log lock
    is (wait=False), and called again with no deadline
    (ccwuji_folder_retry), so a cut beside another folder op waits for it, holding no codeteam lock, instead of
    failing. A retry finding the request folder already made (an earlier try's `folder request` ran and a later
    `need` met the lock) widens it to the record's paths instead of adding it again."""
    host.ensure_ccwuji_repo(team)
    zone_folder, bookmark = host.ensure_zone_folder(team, zone, wait=True)
    path = team.root / "wo" / zone / wo
    path.parent.mkdir(parents=True, exist_ok=True)            # the folder add makes the folder, never its parent
    host.root_links(team, path)
    base = host.out(team.repo, "rev-parse", bookmark)
    rec = {"wo": wo, "zone": zone, "tree": str(path), "workspace": f"rwt-{wo}", "zone_folder": str(zone_folder),
           "bookmark": bookmark, "paths": host.zone_folder_paths(team, zone, paths, checks_folder=zone_folder),
           "cut_paths": paths,
           "cut": host.now(), "base": base, "zone_boundary": base, "v55": True}
    if partners:
        rec["partners"] = partners
    rec.update({key: value for key, value in (("goal", goal), ("done", done)) if value is not None})
    # The record first, as the git cut does: a failed add that left a folder leaves a record folder-remove --force
    # can retire; one that made nothing, whatever it raised, puts back the record a recut found, or leaves none.
    record = team.wo_file(wo)
    prior = record.read_bytes() if record.exists() else None
    team.save_wo(rec)
    revisions = [bookmark, *map(host.wuji_partner, partners)] if partners else bookmark

    def attempt() -> None:
        # A folder that exists was made by an earlier try's `folder request` whose later `need` met the busy lock, so
        # this try adds the rest of the paths to it instead of requesting it again.
        if path.exists():
            host.codeteam_jj.widen_folder(path, rec["paths"], wait=False)
        else:
            host.codeteam_jj.add_request_folder(team.repo, zone_folder, path, rec["workspace"], revisions, rec["paths"],
                                                wait=False)

    try:
        host.ccwuji_folder_retry(attempt, f"wo-cut {wo}")
    except BaseException:
        if not path.exists():
            _put_back(record, prior)
        raise
    # The clone and prepare come before the exclude, as the git cut does, so the build output they bring is marked. A
    # failed prepare exits through die and leaves the folder and its record, which folder-remove --force retires.
    host.clone_build_output(zone_folder, path)
    host.prepare(team, path)
    # Q-58, S-11: marks, best effort, the request folder's build output that exists now;
    # the hourly sweep marks what builds make later.
    host.codeteam_tm.exclude(host.codeteam_tm.build_dirs(path))
    _, refused = host.link_team_skills(path, team.root / "team" / "claude" / "skills")
    if refused:
        print(f"team skills not linked (the repo's .gitignore would show them): {', '.join(refused)}", file=host.sys.stderr)
    return path


def _put_back(record: Path, prior: bytes | None) -> None:
    """The record as it was before the cut: with prior bytes, written whole as save_record writes (a temporary file of
    this writer's own beside it, flushed to disk, then moved into place), so a reader finds the cut's record or the
    prior one; with none, the cut's record removed."""
    if prior is None:
        record.unlink(missing_ok=True)
        return
    temporary = record.with_name(f".{record.name}.{host.os.getpid()}.{host.threading.get_ident()}.tmp")
    try:
        with open(temporary, "wb") as f:
            f.write(prior)
            f.flush()
            host.os.fsync(f.fileno())
        temporary.replace(record)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
