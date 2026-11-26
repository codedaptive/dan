# owed_published: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def owed_published(team: Team, target: str) -> list[dict]:
    """PUBLISHED_FILE's rows that no docs stamp on target covers, in file order. A STAMPS_FILE record covers the
    change IDs it lists when it settled them with no commit, or when its commit is in target's ancestry: a stamp that
    a reset dropped from integration never reached the base, so its rows are owed again. An ancestry git cannot
    answer (a pruned commit) counts as not on target."""
    path = team.dir / STAMPS_FILE
    records = [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.is_file() else []
    covered = {change for record in records
               if record["commit"] is None
               or git(team.repo, "merge-base", "--is-ancestor", record["commit"], target, check=False).returncode == 0
               for change in record["covers"]}
    return [row for row in published_rows(team) if row["change_id"] not in covered]
