# doc_fix_commit: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def doc_fix_commit(team: Team, rec: dict, message: str) -> tuple[str, list[str], list[dict]]:
    """Commit the tree's uncommitted changes, new files included, onto its reviewed tip: the new commit, the files
    it changed and its test moves (doc_fix_facts). The delta is staged in a copy of the tree's index in a temporary
    folder, so a refusal leaves the tree's files, index and HEAD as they were. The refusal keeps doc_fix_refusal's
    reason first and adds doc_fix_crew_refusal's whenever crew documents are in the tree, which names every file left
    uncommitted. The branch moves by compare-and-swap from the tip; the caller saves the records, then reads the real
    index from the new commit, whose files are the tree's files."""
    tree = rec["tree"]
    with tempfile.TemporaryDirectory(prefix="doc-fix-") as scratch:
        index = Path(scratch) / "index"
        real = Path(tree) / out(tree, "rev-parse", "--git-path", "index")
        if real.exists():
            # copy2 keeps the index's mtime: git treats an entry whose file mtime is not older than the index's own
            # as racily clean and rereads it, so a same-size edit in the index's second is still seen as changed.
            shutil.copy2(real, index)
        written, facts = doc_fix_facts(team, rec, dict(os.environ, GIT_INDEX_FILE=str(index)))
        reason = "\n".join(r for r in (doc_fix_refusal(facts), doc_fix_crew_refusal(facts)) if r is not None)
        if reason:
            die(reason)
        (Path(scratch) / "message").write_text(message)
        new = out(tree, "commit-tree", written, "-p", rec["tip"], "-F", str(Path(scratch) / "message"))
    git(tree, "update-ref", "-m", "codeteam-land doc-fix", f"refs/heads/{rec['branch']}", new, rec["tip"])
    return new, facts["changed"], facts["moves"]
