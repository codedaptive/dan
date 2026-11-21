# prepare: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def prepare(team, tree):
    """[land].prepare (e.g. `npm ci --prefer-offline --no-audit`): run in the tree when [land].prepare_key (a
    lockfile; default package-lock.json) changed since it last ran there (no mark yet counts as changed).
    The mark (codeteam-prepared: the key's sha256, or none when the key is absent) lives in the tree's own .jj in a
    v5.5 jj folder, since each jj workspace has its own .jj while its git dir may be absent or shared with other
    folders; else in its git dir.
    An exclusive flock on codeteam-prepare.lock beside the mark covers the check, the run and the mark write, so two
    cuts in one zone folder never run the command at once."""
    cmd = team.c("prepare", None)
    if not cmd:
        return
    key = Path(tree) / team.c("prepare_key", "package-lock.json")
    digest = hashlib.sha256(key.read_bytes()).hexdigest() if key.exists() else "none"
    jj = Path(tree) / ".jj"
    mark_dir = jj if jj.is_dir() else Path(out(tree, "rev-parse", "--path-format=absolute", "--git-dir"))
    mark = mark_dir / "codeteam-prepared"
    with open(mark_dir / "codeteam-prepare.lock", "a") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        if mark.exists() and mark.read_text().strip() == digest:
            return
        r = subprocess.run(cmd, shell=True, cwd=tree, capture_output=True, text=True, env=team_env(team))
        if r.returncode:
            die(f"prepare failed in {tree}: {(r.stdout + r.stderr).strip()[-500:]}", 1)
        mark.write_text(digest + "\n")
