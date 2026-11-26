# move_live_checkout: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def move_live_checkout(team: Team, old: str | None, tip: str) -> None:
    """At a publish, put team.repo's live checkout on the published base: `jj new <base>` in a jj checkout, `git
    checkout --detach <base>` in a git-only one, so it shows the published code. Once it has moved, a checkout with
    a v2/bin/codeteam2 has the codeteam2 loops running from it restarted on that code (restart_repo_loops) when the
    publish's diff from old to tip touches loop code (restart_targets' loops), or when old is None (a first publish,
    nothing to diff) or the diff, or a program file restart_targets reads, cannot be read (it cannot tell); its
    runners are not killed, since they restart themselves between jobs. A checkout with uncommitted changes (its git status; a colocated jj
    checkout's git HEAD is @-, so @'s own changes show) other than unstaged smudged LFS files (lfs_pointer_kept), which move
    with it and keep their content, stays where it is and restarts nothing: one NOTE names each other changed path
    and what to do, with the codeteam2 loop restart it owes once moved, when the loops would have
    restarted. The base has already moved: a git status that fails (die's SystemExit, whose reason die has written
    to stderr) or a failed move, or a kept file's content not written back (OSError), is a NOTE and restarts nothing, and a
    restart that fails with OSError is a NOTE; none is raised past the publish."""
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
        move = f"jj new {base}" if (team.repo / ".jj").is_dir() else f"git checkout --detach {base}"
        owed = " and restart its codeteam2 loops, since its loop code may have changed" \
            if _owes_restart(team, old, tip) else ""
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
    elif _owes_restart(team, old, tip):
        try:
            restart_repo_loops(team, tip)
        except OSError as ex:
            promote_note(team, f"codeteam2 loops not restarted at {tip[:10]}: {ex!r}; restart them by hand")


def _move_live_checkout_error(team: Team, base: str, kept: dict[Path, str]) -> str:
    """Move a clean checkout onto base; what went wrong, or "" once it moved. Each kept file (a smudged LFS file, to its
    committed pointer text) holds that pointer during the move, so jj new's snapshot leaves @ empty rather than
    recording the content in the @ it leaves, and gets its content back afterwards, whether or
    not the move ran; an OSError writing it back is raised."""
    saved = {}
    try:
        for file, pointer in kept.items():
            saved[file] = file.read_bytes()
            file.write_text(pointer)
        if (team.repo / ".jj").is_dir():
            codeteam_jj.put_folder_on(team.repo, base, config=jj_config(team))
            return ""
        moved = git(team.repo, "checkout", "-q", "--detach", base, check=False)
    except (codeteam_jj.JjError, ValueError, OSError, subprocess.CalledProcessError) as ex:
        return str(ex)
    finally:
        for file, content in saved.items():
            file.write_bytes(content)
    return moved.stderr.strip() if moved.returncode else ""


def _owes_restart(team: Team, old: str | None, tip: str) -> bool:
    """Whether the checkout holds v2/bin/codeteam2 and the publish from old to tip touches loop code (restart_targets'
    loops; a rename counts where it was, changed_since); True when old is None or the diff, or a program file
    restart_targets reads, cannot be read, since then it cannot tell."""
    if not (team.repo / "v2" / "bin" / "codeteam2").is_file():
        return False
    if old is None:
        return True
    try:
        files = changed_since(team, old, tip)
        # restart_targets reads the repo's programs (program_modules): one it cannot read (OSError) or decode
        # (ValueError) leaves it unable to tell, as a failed diff does, so it restarts rather than raising.
        return files is None or restart_targets(files, team.repo)["loops"]
    except (OSError, ValueError):
        return True
