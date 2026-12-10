from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def remove_request_tree(team: Team, rec: dict, *, drop: bool = False) -> None:
    """Remove the request folder rec["tree"], the ccwuji request folder named rec["workspace"]
    (codeteam_jj.remove_folder), or with drop, through Wuji's `ccwuji folder remove <tree> --drop`, which removes a folder
    whose branch is not contained in the zone and keeps its tip under refs/wuji/dropped/; a JjError from the removal
    propagates. The security findings and the failed reviews in the folder's guard file are read first
    (security_findings, review_fails); a guard file that cannot be read dies with the folder kept. A joined rec's
    findings are then held for the zone's next publish (hold_security_findings), before the removal, since a joined
    folder's code lands with the zone's next squash; the failed reviews, joined or not, are carried to
    <team.dir>/reviews/<zone>.jsonl (carry_review_fails) for findings-count's G2 count. A removal that raises or dies
    takes both back out. The zone tool's test records (each regular, non-symlink
    root-level `.test-record*` file) are deleted next, when the folder exists; a join does not carry an untracked one
    to the zone (a record the request's history tracks rides in the ccwuji join). A folder still there after the
    removal (or made again since, as a test run's cache) that is a real directory inside the team's wo/ folder holding
    only generated entries (cache_shell) is deleted here; any other is kept. If the folder is still there afterwards,
    this dies, so the caller records the removal only when this returns. Once it is gone, each finding is raised to the orchestrator (raise_security_findings); an unjoined folder was removed
    without a join, so no publish files its findings: they are raised only."""
    tree = host.Path(rec["tree"])
    try:
        findings = host.security_findings(tree)
        fails = host.review_fails(tree)
    except Exception as e:
        host.die(f"{rec['wo']}: its review findings cannot be read: {e}; {tree} kept, nothing recorded")
    hold = host.hold_security_findings(team, rec, findings) if "joined" in rec else host.nullcontext()
    with hold as states, host.carry_review_fails(team, rec, fails):
        if tree.is_dir():
            # The zone tool's records, not work: they go before the folder's removal.
            for record in tree.glob(".test-record*"):
                if record.is_file() and not record.is_symlink():
                    record.unlink()
        if drop:
            host.codeteam_jj.codeteam_ccwuji(["folder", "remove", str(tree), "--drop"], team.repo)
        else:
            host.codeteam_jj.remove_folder(team.repo, rec["workspace"])
        if host.cache_shell(tree) and (team.root / "wo").resolve() in tree.resolve().parents:
            host.shutil.rmtree(tree)
        if host.os.path.lexists(tree):
            host.die(f"{rec['wo']}: {tree} is still there; nothing recorded")
    host.raise_security_findings(team, rec, findings, states)

