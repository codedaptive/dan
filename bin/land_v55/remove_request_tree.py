from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def remove_request_tree(team: Team, rec: dict, cfg: Path) -> None:
    """Remove the request folder rec["tree"] and its jj workspace rec["workspace"]; a JjError from jj's removal
    propagates. The security findings in the folder's guard file are read first (security_findings); a guard file
    that cannot be read dies with the folder kept. The zone tool's test records (each regular, non-symlink
    root-level `.test-record*` file) are deleted next, when the folder exists; a join does not carry them to the
    zone. A folder jj leaves behind because it no longer knows the workspace is deleted by remove_kept_tree. If the
    folder is still there afterwards, it dies, so the caller records the removal only when this returns. Once it is
    gone, each finding is raised to the orchestrator (raise_security_findings), and held for the zone's next publish
    when rec is joined, since a joined folder's code lands with the zone's next squash; an unjoined one never lands."""
    tree = host.Path(rec["tree"])
    try:
        findings = host.security_findings(tree)
    except Exception as e:
        host.die(f"{rec['wo']}: its review findings cannot be read: {e}; {tree} kept, nothing recorded")
    if tree.is_dir():
        # jj refuses to remove a workspace holding files it never snapshots, and land's jj config never tracks these.
        for record in tree.glob(".test-record*"):
            if record.is_file() and not record.is_symlink():
                record.unlink()
    host.codeteam_jj.remove_folder(team.repo, rec["workspace"], config=cfg)
    if tree.is_dir():
        host.remove_kept_tree(team, rec, cfg)
    if host.os.path.lexists(tree):
        host.die(f"{rec['wo']}: {tree} is still there; nothing recorded")
    host.raise_security_findings(team, rec, findings, hold="joined" in rec)
