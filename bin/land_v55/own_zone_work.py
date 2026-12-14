from __future__ import annotations

host: object


def own_zone_work(team: Team, zone: str, word: str) -> list[str]:
    """Partner-side request saves of zone outside its current history and its published squash sources."""
    fields = ("%H%x00%(trailers:key=Wuji-Zone,valueonly,separator=%x1f)"
              "%x00%(trailers:key=Wuji-Request,valueonly,separator=%x1f)")
    branch = f"refs/heads/zone/{zone}"
    log = host.git(team.repo, "log", f"--format={fields}", host.partner_side(team, word), "--not", branch,
                   *_squash_sources(team.repo, branch), "--")
    commits = []
    for row in log.stdout.splitlines():
        commit, zones, requests = row.split("\x00")
        if requests and zone in zones.split("\x1f"):
            commits.append(commit)
    return commits


def _squash_sources(repo: Path, branch: str) -> list[str]:
    """Keep only squash tips still available as commits, even after Git has pruned old history."""
    history = host.git(repo, "log", "--format=%(trailers:key=Wuji-Squash-Of,valueonly)", branch, "--")
    tips = {line for line in history.stdout.splitlines() if host.re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", line)}
    if not tips:
        return []
    objects = host.subprocess.run(["git", "cat-file", "--batch-check=%(objectname) %(objecttype)"],
                                  cwd=repo, input="\n".join(sorted(tips)) + "\n", text=True, capture_output=True)
    if objects.returncode:
        host.die(f"cannot check squash sources for {branch}: {objects.stderr.strip()}", 1)
    return [line.removesuffix(" commit") for line in objects.stdout.splitlines() if line.endswith(" commit")]
