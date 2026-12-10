# stamp_in_landing: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

_COVERS_KEY = "Docs-Stamp-Covers"     # the stamp commit's trailer: the change IDs it stamped

def stamp_in_landing(team: Team, rec: dict, folder: Path) -> str | None:
    """The docs stamp on a v5.5 team with [land.docs] enabled (SPEC v5.5 §8 step 4): made
    in the landing, after G6 has landed rec and before G7 or a publish without G7, so G7 tests it with the batch.
    One stamp, docs-stamp-<rec's position[:10]>, covers every published squash no stamp on rec's base covers
    (owed_published). It is written into folder, the integration folder, and only the paths it adds to folder's
    `git status` (build output already there stays out) are committed onto integration with `ccwuji commit-files`
    (codeteam_jj.commit_files), message ending with a `Docs-Stamp-Covers:` trailer naming the owed change IDs, then
    MADE_BY; integration's new tip is recorded as this tool's position. Then the STAMPS_FILE record {time, name,
    commit, made_by, covers} is appended, commit null when nothing was taken or changed. Owed rows a covers trailer in
    rec's base's history names are not owed: a stamp that committed is never made again while its commit stays in
    the base's history, even when recording the position or appending its STAMPS row failed. No stamp is made when
    integration's history since rec's base already holds a commit with such a trailer: that is the landing's own
    stamp, and an add to the landed batch (§8, "Adding to a landed batch") makes none unless that stamp failed.
    Returns the name when a commit was made, else None; also None, running nothing, on a team not v5.5 or with docs off,
    and when nothing is owed. Any failure is never raised: the error is logged in team.log as `docs_stamp_error`
    and printed, and None is returned. A failure before the commit puts the stamp's paths back in folder, records
    nothing and leaves integration unmoved, so the next landing owes the same rows. A failure after it (recording
    the position, appending the STAMPS row) leaves the commit on integration, and its trailer covers those rows."""
    if not (team.v55 and (team.cfg.get("docs") or {}).get("enabled")):
        return None
    before = None
    try:
        if _stamped_on(team, f"{rec['base']}..refs/heads/{team.integration}"):
            return None
        stamped = _stamped_on(team, rec["base"])
        owed = [row for row in owed_published(team, rec["base"]) if row["change_id"] not in stamped]
        if not owed:
            return None
        name = f"docs-stamp-{rec['position'][:10]}"
        take = published_doc_rows(team, owed, rec["base"])
        before = _changed(folder)
        covers = [row["change_id"] for row in owed]
        commit = _commit(team, rec, folder, name, take, before, covers) if take else None
        with (team.dir / STAMPS_FILE).open("a") as log:
            log.write(json.dumps({"time": now(), "name": name, "commit": commit, "made_by": "codeteam-land",
                                  "covers": covers}) + "\n")
    except (Exception, SystemExit) as e:        # git's die() exits; the landing goes on either way
        if before is not None:
            _put_back(folder, _changed(folder) - before)
        team.log({"time": now(), "change_id": rec.get("change_id"), "docs_stamp_error": f"{type(e).__name__}: {e}"})
        print(f"docs stamp: {e}")
        return None
    return name if commit else None


def _stamped_on(team: Team, revisions: str) -> set[str]:
    """The change IDs the Docs-Stamp-Covers trailers of the commits git log lists for revisions name."""
    return set(out(team.repo, "log", "--fixed-strings", f"--grep={_COVERS_KEY}: ",
                   f"--format=%(trailers:key={_COVERS_KEY},valueonly,unfold)", revisions).split())


def _commit(team: Team, rec: dict, folder: Path, name: str, take: list[dict],
            before: set[str], covers: list[str]) -> str | None:
    """Write the stamp, staging only its own paths before the after step, and commit the paths it changed; the new
    commit, or None when it changed nothing."""
    write_publish_stamp(team, folder, rec["base"], take, lambda: _stage(folder, _changed(folder) - before))
    paths = sorted(_changed(folder) - before)
    if not paths:
        return None
    commit = codeteam_jj.commit_files(folder, paths, f"docs: versions, dates and changelog entries for landing "
                                      f"{rec['position'][:10]} ({len(take)} squash{'es' if len(take) != 1 else ''})"
                                      f"\n\n{_COVERS_KEY}: {' '.join(covers)}\n{MADE_BY}")
    position = out(team.repo, "rev-parse", f"refs/heads/{team.integration}")
    record_positions(team, {f"refs/heads/{team.integration}": position}, "docs-stamp")
    print(f"docs stamp {name} on {team.integration} at {position}")
    return commit


def _stage(folder: Path, paths: set[str]) -> None:
    """Stage paths, and nothing else in folder."""
    if paths:
        git(folder, "add", "-A", "--", *sorted(paths))


def _changed(folder: Path) -> set[str]:
    """The paths folder's `git status` names, untracked files one by one, rename sources included."""
    fields = git(folder, "status", "--porcelain", "-z", "--untracked-files=all", check=False).stdout.split("\0")
    paths, renamed = set(), False
    for field in fields:
        if renamed:
            paths.add(field)
            renamed = False
        elif field:
            paths.add(field[3:])
            renamed = field[0] in "RC"
    return paths


def _put_back(folder: Path, paths: set[str]) -> None:
    """Return paths to HEAD: unstage them, restore those HEAD holds and delete the others, file by file."""
    if not paths:
        return
    tracked = set(git(folder, "ls-tree", "-r", "-z", "--name-only", "HEAD", "--", *sorted(paths),
                      check=False).stdout.split("\0")) - {""}
    if tracked:
        git(folder, "restore", "--source=HEAD", "--staged", "--worktree", "--", *sorted(tracked), check=False)
    new = sorted(paths - tracked)
    if new:
        git(folder, "rm", "--cached", "-q", "--ignore-unmatch", "--", *new, check=False)
    for path in new:
        (folder / path).unlink(missing_ok=True)
