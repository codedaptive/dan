# made_stale: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def made_stale(team: Team, rec: dict, rewritten: list[str]) -> list[str]:
    """The lock files among those a Stage 2 build rewrote that the work order made stale: its own changes include a
    manifest that feeds the lock, in the lock's folder or below it, and change what the lock records from it
    (lock_inputs) (Orc-Tessera #4210, D431: a crate joined the workspace with no lock entry, the build regenerated
    Cargo.lock, Stage 2 passed, and every lane's build has rewritten the promoted lock since). A lock that was already
    stale on integration stays a notice (restore_build_changes, D345), so one stale lock never fails every gate, and
    so does a manifest change the lock does not record, such as a description (codeteam-jj S-12, D441). Unreadable
    history fails nothing."""
    locks = [f for f in rewritten if os.path.basename(f) in LOCK_MANIFESTS]
    if not locks:
        return []
    tree = rec["tree"]
    try:
        base = own_base(team, tree)
        own = changed_files(tree, base)
    except (subprocess.CalledProcessError, OSError):
        return []

    def text_at(rev, f):
        shown = git(tree, "show", f"{rev}:{f}", check=False)
        return shown.stdout if shown.returncode == 0 else None

    def changes_inputs(f):
        name = os.path.basename(f)
        return lock_inputs(name, text_at(base, f)) != lock_inputs(name, text_at("HEAD", f))

    def feeds(lock):
        folder = os.path.dirname(lock)
        return any(os.path.basename(f) == LOCK_MANIFESTS[os.path.basename(lock)]
                   and (not folder or f.startswith(folder + "/")) and changes_inputs(f) for f in own)
    try:
        return [lock for lock in locks if feeds(lock)]
    except OSError:
        return []
