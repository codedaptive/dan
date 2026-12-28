from dan.landing.documents.squash import squash_source
from dan.landing.folders.contained_in_tip import contained_in_tip
from dan.landing.positions.landed_squash import landed_squash
from dan.landing.shared.commands import git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def unpublished_commit(ports: LandingPorts, team: Team, rec: dict) -> str | None:
    base = team.m.get("base", "main")
    refusal = f"{rec['wo']}: --force removes a joined request only when its work is on {base}: "
    joined_tip = rec.get("joined_tip", "")
    if not joined_tip:
        return refusal + "no joined commit is recorded"
    ref = f"refs/heads/{base}"
    base_tip = ports.git_history.refs(str(team.repo), (ref,)).get(ref)
    if not base_tip:
        return refusal + f"{base} is missing; joined commit {joined_tip}"
    if contained_in_tip(ports, team, rec, joined_tip, base_tip):
        return None
    history = git(ports, team.repo, "rev-list", "--first-parent", base_tip, "--not", joined_tip, check=False)
    missing = refusal + f"{base} {base_tip} lacks its joined commit {joined_tip}"
    if history.returncode:
        return missing
    for commit in history.stdout.splitlines():
        squash = landed_squash(ports, team.repo, commit)
        if not squash:
            continue
        try:
            source = squash_source(*ports.commit_header(team.repo, squash["commit"]))
        except ValueError:
            continue
        if not git(ports, team.repo, "merge-base", "--is-ancestor", joined_tip, source, check=False).returncode:
            return None
    return missing
