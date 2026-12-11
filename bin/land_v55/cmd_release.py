from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_release(team: Team, a) -> None:
    """The publisher's step (SPEC v5.5 §12, "The publisher's step is code"): move main to a.commit. Refused (exit 5)
    off a team switched to it (release_team) or from any seat but a backporter's (backporter_seats, by
    CODETEAM_SESSION). Exit 3, nothing moved: a.commit does not resolve, is not on the base or does not have main
    as an ancestor (§12 step 3), lacks its G9 pass (a validation_rows row with result pass; §12 step 1) or, with
    --hotfix, its hotfix-tested record instead (hotfix_tested; §12 step 6), or carries an open security finding in
    main..a.commit (release_findings, every one named on one line; §12 step 2). Then candidate moves to it and main
    to candidate, fast-forward only, and both are pushed (_move), and the live checkout follows main with the
    restarts it owes (move_live_checkout; §12 step 4, §9 step 8)."""
    host.require_v55("release", team)
    if not host.release_team(team):
        host.die(f"release refused: team {team.manifest.stem} is not switched to the release step "
                 "([land] release = true)")
    seats = host.backporter_seats(team)
    if host.os.environ.get("CODETEAM_SESSION") not in seats:
        host.die(f"release refused: only {' or '.join(seats) or 'a Backporter seat'} runs release")
    resolved = host.git(team.repo, "rev-parse", "--verify", "-q", f"{a.commit}^{{commit}}", check=False)
    if resolved.returncode:
        host.die(f"release {a.commit}: no such commit in {team.repo}", host.GATE)
    sha = resolved.stdout.strip()
    base = team.m.get("base", "main")
    if not (_ancestor(team, sha, f"refs/heads/{base}") and _ancestor(team, "refs/heads/main", sha)):
        host.die(f"release {sha}: not a {base} commit that main is an ancestor of", host.GATE)
    _require_evidence(team, sha, a.hotfix)
    if findings := host.release_findings(team, sha):
        host.die(f"release {sha} refused: open security findings in main..{sha[:10]}: " + "; ".join(
            f"{f.get('id')} severity {f.get('severity')} at {f.get('where')} (zone {f.get('zone')})"
            for f in findings), host.GATE)
    old_main = host.git(team.repo, "rev-parse", "refs/heads/main").stdout.strip()
    _move(team, sha, old_main)
    host.move_live_checkout(team, old_main, sha)
    print(f"released {sha} to main")


def _ancestor(team: Team, older: str, newer: str) -> bool:
    return host.git(team.repo, "merge-base", "--is-ancestor", older, newer, check=False).returncode == 0


def _require_evidence(team: Team, sha: str, hotfix: bool) -> None:
    """Exit 3 unless sha has what release takes: with hotfix its hotfix-tested record (a ccwuji failure exits 1),
    else a passing G9 row."""
    if hotfix:
        with host.jj_failures(f"release {sha}"):
            tested = host.hotfix_tested(team, sha)
        if not tested:
            host.die(f"release {sha} refused: no hotfix-tested record on it", host.GATE)
    elif not any(row.get("commit") == sha and row.get("result") == "pass" for row in host.validation_rows(team)):
        host.die(f"release {sha} refused: G9 (validate-run) has not passed it", host.GATE)


def _move(team: Team, sha: str, old_main: str) -> None:
    """Candidate to sha, then main to candidate, each with its old value as the guard, then both pushed to origin
    without force, so the remote takes only a fast-forward. A candidate sha does not descend from exits 3. A live
    checkout on main or candidate is detached at its commit first, so the moves leave its tree as it was. A git
    failure exits 1 with git's last line."""
    candidate = host.git(team.repo, "rev-parse", "--verify", "-q", "refs/heads/candidate", check=False).stdout.strip()
    if candidate and not _ancestor(team, candidate, sha):
        host.die(f"release {sha} refused: candidate {candidate[:10]} is not an ancestor of it", host.GATE)
    head = host.git(team.repo, "symbolic-ref", "-q", "HEAD", check=False).stdout.strip()
    steps = [("checkout", "-q", "--detach")] if head in ("refs/heads/main", "refs/heads/candidate") else []
    steps += [("update-ref", "refs/heads/candidate", sha, candidate), ("update-ref", "refs/heads/main", sha, old_main),
              ("push", "-q", "origin", f"{sha}:refs/heads/candidate", f"{sha}:refs/heads/main")]
    for step in steps:
        done = host.git(team.repo, *step, check=False)
        if done.returncode:
            lines = (done.stderr or done.stdout).strip().splitlines()
            host.die(f"release {sha}: git {step[0]} failed: {lines[-1] if lines else done.returncode}", 1)
