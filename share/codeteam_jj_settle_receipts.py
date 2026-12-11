"""settle_receipts: finish a ccwuji join or replay paused only on receipt files, for codeteam_jj.settle_receipts;
_take_onto: write receipt files as a revision holds them, also for codeteam_jj._ccwuji_squash_settled."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _receipt(path):
    # ccjin's receipt files: written by every check run and renamed on each one, so two requests that ran the same
    # check from one base receipt always conflict on it (rename/rename), and the check runs again after a join anyway.
    # They sit at the repository top, as ccwuji init's --receipts 'validation/jin/**' '.jin/**' names them; a nested
    # pkg/validation/jin/ is code.
    return path.startswith(("validation/jin/", ".jin/"))


def settle_receipts(repo, folder, onto, *, run, actor=None):
    """Finish a ccwuji join or replay in folder paused only on ccjin receipt files (validation/jin/ and .jin/, at the
    repository top): per conflicted commit `ccwuji resolve` writes the files (files-written), each takes its version at
    onto (`git show <onto>:<file>` in repo) or is removed when onto has none, and `ccwuji resolve` again applies the
    commit or stops at the next conflicted one. True when it finished; False when a conflict in any other file, or an
    answer it does not know, leaves it paused for the lane (SPEC v5.5 §11, "A conflict only on receipt files").
    ccwuji only: it calls codeteam_ccwuji, passing actor to `ccwuji resolve`: a zone folder's resolve requires one
    (_ccwuji_squash_settled passes ACTOR), and join's, in a request folder, passes none. No zone is assumed: join
    passes the zone's ref; other callers may pass the base."""
    import os
    for _ in range(60):
        try:
            answer = host.codeteam_ccwuji(["resolve"], folder, actor=actor, run=run)
        except host.JjError as error:
            answer = error.answer or {}
        outcome, files = answer.get("outcome"), list(answer.get("files") or [])
        if outcome == "still-marked":
            files = [os.path.relpath(os.path.join(root, name), folder)
                     for top in ("validation/jin", ".jin") for root, _, names in os.walk(os.path.join(folder, top))
                     for name in names if b"<<<<<<<" in open(os.path.join(root, name), "rb").read()]
        if outcome in ("files-written", "still-marked"):
            if not files or not all(_receipt(f) for f in files):
                return False
            _take_onto(repo, folder, onto, files)
        elif outcome == "conflicted":
            if not all(_receipt(f) for f in files):
                return False
        else:
            return bool(answer.get("ok"))
    return False


def _take_onto(repo, folder, onto, files):
    """Write each of files in folder as `git show <onto>:<file>` in repo gives it, or remove it where onto has none."""
    import os
    for f in files:
        path = os.path.join(folder, f)
        shown = host.subprocess.run(["git", "-C", str(repo), "show", f"{onto}:{f}"], capture_output=True)
        if shown.returncode == 0:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            open(path, "wb").write(shown.stdout)
        elif os.path.exists(path):
            os.remove(path)
