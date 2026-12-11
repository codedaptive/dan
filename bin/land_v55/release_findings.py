from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def release_findings(team: Team, sha: str) -> list[dict]:
    """The open security findings a release of sha would carry onto main (SPEC v5.5 §12 step 2): those of each
    published change (published_rows) whose commit is in main..sha, in publish order. A git failure exits 1 (run)."""
    commits = set(host.git(team.repo, "rev-list", f"refs/heads/main..{sha}").stdout.split())
    changes = dict.fromkeys(row["change_id"] for row in host.published_rows(team) if row.get("commit") in commits)
    return [finding for change in changes for finding in host.load_findings(team, change)
            if finding.get("kind") == "security" and finding.get("state") == "open"]
