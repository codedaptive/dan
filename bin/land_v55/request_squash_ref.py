from __future__ import annotations

host: object


def request_squash_ref(team: Team, key: str) -> tuple[str, str, str] | None:
    """For a `docs:<request>` key, the request squash at refs/wuji/request-squash/<zone>/<request> as (its zone, its
    commit, its change ID: the commit's Wuji-Change-Id trailer), read with git in team.repo; None for any other key or
    when there is no such ref."""
    if not key.startswith("docs:"):
        return None
    git = host.codeteam_jj._git
    refs = git(["for-each-ref", "--format=%(refname) %(objectname)", "refs/wuji/request-squash/"], team.repo).stdout
    for line in refs.splitlines():
        ref, commit = line.split()
        zone, _, request = ref.removeprefix("refs/wuji/request-squash/").rpartition("/")
        if f"docs:{request}" == key:
            trailer = git(["log", "-1", "--format=%(trailers:key=Wuji-Change-Id,valueonly)", commit], team.repo)
            return zone, commit, trailer.stdout.strip()
    return None
