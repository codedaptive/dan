# move_live_checkout: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def move_live_checkout(team: Team, old: str | None, tip: str) -> None:
    """At a publish, put team.repo's live checkout on the published base, so it shows the published code: `jj new
    <base>` in a jj checkout under history jj, `git checkout --detach <base>` under ccwuji (whatever .jj remains, SPEC
    v5.5 §9 step 8) and in a git-only one. Once it has moved, the restarts the publish's diff from old to tip owes
    (_owed_restarts) follow: a checkout with a v2/bin/codeteam2 has the codeteam2 loops running from it restarted on
    that code (restart_repo_loops) when the diff touches loop code; a checkout holding bin/codeteam-land has every
    landing, recheck and validation runner whose program it is asked to restart (request_runner_restarts; each restarts
    itself between jobs) when the diff touches the landing tool, and only the runners whose manifest is a
    teams/<team>.toml of the checkout the diff changed when it does not; and codeteam's own checkout (own_checkout) has
    the build queue's restart requested (request_buildq_restart) when it touches build-queue code, with the changed
    build-queue files. Each is owed when old is None (a first publish, nothing to diff) or the diff, or a program file
    restart_targets reads, cannot be read (it cannot tell). A checkout with uncommitted changes (its git status; under
    jj a colocated checkout's git HEAD is @-, so @'s own changes show) other than unstaged LFS files that are smudged or
    hold the committed pointer itself (lfs_pointer_kept), which move with it and keep their content, stays where it is
    and restarts and requests nothing: one NOTE names each other changed path and what to do, with the loop, runner and
    build-queue restarts it owes once moved. The base has already moved: a git status that fails (die's SystemExit,
    whose reason die has written to stderr), a history that cannot be read (JjError) or a failed move, or a kept file's
    content not written back (OSError), is a NOTE and restarts nothing, and a restart or restart request that fails with
    OSError is a NOTE; none is raised past the publish."""
    base = team.m.get("base", "main")
    try:
        dirty = uncommitted({"tree": str(team.repo), "paths": ["."]}, except_records=True)
    except (SystemExit, OSError, subprocess.CalledProcessError) as ex:
        promote_note(team, f"live checkout {team.repo} not moved to {base} at {tip[:10]}: its git status failed: "
                           f"{ex!r}")
        return
    kept = {line: pointer for line in dirty.splitlines() if (pointer := lfs_pointer_kept(team.repo, base, line))}
    paths = [path for line in dirty.splitlines() if line not in kept for path in line[3:].split(" -> ")]
    if paths:
        try:
            move = f"jj new {base}" if _jj_moves(team) else f"git checkout --detach {base}"
        except codeteam_jj.JjError as ex:
            promote_note(team, f"live checkout {team.repo} not moved to {base} at {tip[:10]}: its history cannot be "
                               f"read: {ex}. Changed: {' '.join(paths)}")
            return
        owed = _owed_wording(*_owed_restarts(team, old, tip))
        promote_note(team, f"live checkout {team.repo} not moved to {base} at {tip[:10]}: commit or restore its "
                           f"uncommitted changes, then run {move} there{owed}. Changed: {' '.join(paths)}")
        return
    try:
        error = _move_live_checkout_error(team, base, {team.repo / line[3:]: pointer for line, pointer in kept.items()})
    except OSError as ex:      # writing a kept file's content back failed; git lfs checkout restores it from the store
        promote_note(team, f"live checkout {team.repo} at {tip[:10]}: an LFS file's content was not written back "
                           f"after the move: {ex!r}; run git lfs checkout there")
        return
    if error:
        promote_note(team, f"live checkout {team.repo} not moved to {base} at {tip[:10]}: {error}")
        return
    loops, buildq, runners = _owed_restarts(team, old, tip)
    if loops:
        try:
            restart_repo_loops(team, tip)
        except OSError as ex:
            promote_note(team, f"codeteam2 loops not restarted at {tip[:10]}: {ex!r}; restart them by hand")
    if runners is None or runners:
        try:
            request_runner_restarts(team, tip, runners)
        except OSError as ex:
            promote_note(team, f"landing runners not restarted at {tip[:10]}: {ex!r}; restart them by hand")
    if buildq is not None:
        try:
            request_buildq_restart(buildq_dir(), tip, buildq)
        except OSError as ex:
            promote_note(team, f"build queue restart not requested at {tip[:10]}: {ex!r}; restart it by hand")


def _move_live_checkout_error(team: Team, base: str, kept: dict[Path, str]) -> str:
    """Move a clean checkout onto base; what went wrong, or "" once it moved. Each kept file (a smudged or
    pointer-holding LFS file, to its committed pointer text) holds that pointer during either move, so jj new's
    snapshot does not record the content in the @ it leaves and git checkout neither refuses nor carries a modified
    file, and gets its content back afterwards, whether or not the move ran; an OSError writing it back is raised."""
    saved = {}
    try:
        for file, pointer in kept.items():
            saved[file] = file.read_bytes()
            file.write_text(pointer)
        if _jj_moves(team):
            codeteam_jj.put_folder_on(team.repo, base, config=jj_config(team))
            return ""
        moved = git(team.repo, "checkout", "-q", "--detach", base, check=False)
    except (codeteam_jj.JjError, ValueError, OSError, subprocess.CalledProcessError) as ex:
        return str(ex)
    finally:
        for file, content in saved.items():
            file.write_bytes(content)
    return moved.stderr.strip() if moved.returncode else ""


def _jj_moves(team: Team) -> bool:
    """Whether the checkout moves with jj: it has a .jj folder and its history is jj; under ccwuji git moves it.
    Raises codeteam_jj.JjError when the history cannot be read."""
    return (team.repo / ".jj").is_dir() and codeteam_jj.history() != "ccwuji"


def _owed_restarts(team: Team, old: str | None, tip: str) -> tuple[bool, list[str] | None, set[Path] | None]:
    """What the publish from old to tip owes, from one diff (changed_since; a rename counts where it was): whether
    the codeteam2 loops restart (the checkout holds v2/bin/codeteam2 and restart_targets' loops), the changed
    build-queue files (in program_modules' bin/codeteam-buildq or under bin/buildq/) when the build queue's restart
    is owed (own_checkout and restart_targets' buildq), else None, and which landing runners are asked to restart:
    None for every one (the checkout holds bin/codeteam-land and restart_targets' runners), else the resolved paths
    of the checkout's teams/<team>.toml files the diff changed, whose runners are asked (empty when it does not hold
    bin/codeteam-land). When old is None or the diff, or a program file restart_targets reads, cannot be read, all
    three are owed, since it cannot tell, with the files it knows."""
    loops_gate = (team.repo / "v2" / "bin" / "codeteam2").is_file()
    runners_gate = (team.repo / "bin" / "codeteam-land").is_file()
    own = own_checkout(team)
    if not (loops_gate or runners_gate or own):
        return False, None, set()
    files, runs, targets = None, set(), None
    try:
        files = None if old is None else changed_since(team, old, tip)
        runs = codeteam_program_modules.program_modules(team.repo, "bin/codeteam-buildq") if own else set()
        targets = None if files is None else restart_targets(files, team.repo)
    # restart_targets and program_modules read the repo's programs: one they cannot read (OSError) or decode
    # (ValueError) leaves it unable to tell, as a failed diff does, so every restart is owed rather than raised.
    except (OSError, ValueError):
        pass
    loops = loops_gate and (targets is None or targets["loops"])
    runners: set[Path] | None = set()
    if runners_gate:
        runners = None if targets is None or targets["runners"] else {
            (team.repo / path).resolve() for path in files
            if path.startswith("teams/") and path.count("/") == 1 and path.endswith(".toml")}
    if not own or (targets is not None and not targets["buildq"]):
        return loops, None, runners
    return loops, [path for path in files or [] if path in runs or path.startswith("bin/buildq/")], runners


def _owed_wording(loops: bool, buildq: list[str] | None, runners: set[Path] | None) -> str:
    """The dirty-checkout NOTE's tail naming the restarts owed once it has moved (the landing runners when every one,
    or some, is owed); "" when none is."""
    owed = [name for name, due in (("its codeteam2 loops", loops), ("its landing runners", runners is None or runners),
                                   ("the build queue", buildq is not None)) if due]
    if not owed:
        return ""
    listed = owed[0] if len(owed) == 1 else f"{', '.join(owed[:-1])} and {owed[-1]}"
    return f" and restart {listed}, since their code may have changed"
