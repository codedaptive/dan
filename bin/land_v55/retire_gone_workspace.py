from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# The cache directories a test run leaves in a folder: pytest's and Python's (_generated also takes the zone tool's
# .test-record* files).
_CACHE_DIRS = {".pytest_cache", "__pycache__"}


def retire_gone_workspace(team: Team, rec: dict, retired: Path | None, cfg: Path) -> None:
    """Retire the record of a request whose folder rec["tree"] is gone_workspace's (no jj workspace of team.repo, no
    git work tree): folder-remove's route for a folder jj and git can no longer remove. It dies, changing nothing,
    while jj's workspace list names rec["workspace"] (workspace_listed; a failing list dies too), for a folder outside
    the team's wo/ folder, and when the folder's guard file cannot be read for its security findings. It deletes the
    folder only when every top-level entry is a generated cache (a real `.pytest_cache` or `__pycache__` directory,
    or a regular `.test-record*` file), and keeps it otherwise. A deleted folder's live record is retired by
    retire_request (removed_by "folder-remove"), and a retired record (retired, its path) gains removed_by and
    folder_removed. A kept folder's live record becomes <wo>.retired.json with retired and a retired_reason naming the
    folder and its other entries, and no removed_by, so a folder-remove once the folder is cleared deletes it through
    the retired record; a kept folder's retired record is left as it is. A joined record's findings are held for the
    zone's next publish (hold_security_findings) around the delete and the record step; an unjoined record's are
    raised only, each NOTE saying it was retired without a join and whether its folder was deleted or kept. It prints
    one line saying whether the folder was deleted or kept, and why, then raises the findings
    (raise_security_findings)."""
    tree = host.Path(rec["tree"])
    if host.workspace_listed(team, rec, cfg):
        host.die(f"{rec['wo']}: jj still lists workspace {rec['workspace']}; {tree} not removed")
    wo_root = (team.root / "wo").resolve()
    if wo_root not in tree.resolve().parents:
        host.die(f"{rec['wo']}: {tree} is not inside {wo_root}; not removed")
    try:
        findings = host.security_findings(tree)
    except Exception as e:
        host.die(f"{rec['wo']}: its review findings cannot be read: {e}; {tree} kept, nothing recorded")
    kept = ", ".join(sorted(entry.name for entry in tree.iterdir() if not _generated(entry))[:10])
    joined = "joined" in rec
    with host.hold_security_findings(team, rec, findings) if joined else host.nullcontext() as states:
        if not kept:
            host.shutil.rmtree(tree)
        _retire(team, rec, retired, tree, kept)
    fate = "kept" if kept else "deleted"
    if not joined:
        states = [f"Held nothing: {rec['wo']} was retired without a join and its folder {tree} was {fate}, so no "
                  "publish files it; it is raised only."] * len(findings)
    print(f"retired request {rec['wo']} ({rec['workspace']}): {tree} {fate}: not a jj workspace, "
          f"{f'holds {kept}' if kept else 'held only generated caches'}")
    host.raise_security_findings(team, rec, findings, states)


def _retire(team: Team, rec: dict, retired: Path | None, tree: Path, kept: str) -> None:
    """Record the retirement: removed_by "folder-remove" when the folder was deleted; for a kept folder, a live record
    moves to <wo>.retired.json with no removed_by, and a retired record stays as it is."""
    if retired is None and not kept:
        host.retire_request(team, rec, "folder-remove", quiet=True)
    elif retired is None:
        live = team.wo_file(rec["wo"])
        rec["retired"] = host.now()
        rec["retired_reason"] = f"folder {tree} kept: not a jj workspace, holds more than generated caches: {kept}"
        host.save_record(live.with_suffix(".retired.json"), rec)
        live.unlink(missing_ok=True)
    elif not kept:
        rec["removed_by"] = "folder-remove"
        rec["folder_removed"] = host.now()
        host.save_record(retired, rec)


def _generated(entry: Path) -> bool:
    """Whether a top-level folder entry is a generated cache a test run leaves."""
    if entry.is_symlink():
        return False
    if entry.name in _CACHE_DIRS:
        return entry.is_dir()
    return entry.name.startswith(".test-record") and entry.is_file()
