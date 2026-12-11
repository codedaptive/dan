from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def hotfix_tested(team: Team, sha: str) -> bool:
    """Whether the commit sha carries its hotfix's `hotfix-tested` record (SPEC v5.5 §22 step 9), which `release
    --hotfix` takes in place of a G9 pass (§12 step 6): ccwuji evidence, read with `ccwuji evidence list <sha>` in
    the team's repo. A ccwuji failure raises codeteam_jj.JjError."""
    answer = host.codeteam_jj.codeteam_ccwuji(["evidence", "list", sha], team.repo)
    return any(record.get("name") == "hotfix-tested" for record in answer.get("records") or [])
