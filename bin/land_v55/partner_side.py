from __future__ import annotations

host: object


def partner_side(team: Team, word: str) -> str:
    partner, slash, _ = word.partition("/")
    if slash:
        request = f"refs/heads/req/{host.wuji_partner(word)}"
        if not host.git(team.repo, "rev-parse", "-q", "--verify", request, check=False).returncode:
            return request
    return f"refs/heads/zone/{partner}"
