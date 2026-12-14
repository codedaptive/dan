from __future__ import annotations

host: object


def partner_merge_conflicts(team: Team, bookmark: str, partners: list[str]) -> tuple[str, list[str]] | None:
    previous = f"refs/heads/{bookmark}"
    for index, word in enumerate(partners, 1):
        side = host.partner_side(team, word)
        merge = host.git(team.repo, "merge-tree", "--write-tree", "--name-only", "--no-messages",
                         previous, side, check=False)
        if merge.returncode == 1:
            return word, merge.stdout.splitlines()[1:]
        if merge.returncode:
            host.die(f"cannot check merge with partner {word}: {merge.stderr.strip()}", 1)
        if index < len(partners):
            previous = host.out(team.repo, "commit-tree", merge.stdout.strip(), "-p", previous, "-p", side,
                                "-m", f"Check merge with {word}")
    return None
