from dan.landing.publication.followups import published_squash, squash_wos
from dan.landing.review.findings import all_findings
from dan.landing.review.publications import published_rows
from dan.landing.shared.commands import out
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def _reason(finding: dict, revisions: str) -> str | None:
    fid = finding["id"]
    kind = finding.get("kind", "?")
    severity = finding.get("severity", "?")
    where = finding.get("where", "?")
    zone = finding.get("zone", "?")
    status = f"is open on a change in {revisions}"
    if kind == "security":
        return f"security finding {fid} {status}: sev {severity}, {where}, zone {zone}"
    if str(severity) == "1":
        return f"severity-1 finding {fid} ({kind}) {status}: {where}, zone {zone}"
    if finding.get("by") == "validation":
        return f"validation failure {fid} {status}: {finding.get('test') or where}, zone {zone}"
    return None


def _published_range(
    ports: LandingPorts, team: LandingTeam, commits: set[str]
) -> tuple[set[str], set[str], list[str]]:
    changes = set()
    wos = set()
    refusals = []
    for row in published_rows(ports, team):
        if row["commit"] not in commits:
            continue
        changes.add(row["change_id"])
        if "wos" in row:
            wos.update(row["wos"])
            continue
        squash = published_squash(ports, team.repo, row)
        orders = squash_wos(ports, team.repo, squash) if squash is not None else None
        if orders is None:
            refusals.append(
                f"the work orders of change {row['change_id']} (published at {row['commit']}) could not be read, "
                "so findings filed on its work orders cannot be checked; fill them with "
                f"codeteam-land {team.manifest} backfill-wos --since {row['time']}"
            )
        else:
            wos.update(orders)
    return changes, wos, refusals


def publish_refusals(ports: LandingPorts, team: LandingTeam, main: str, candidate: str) -> list[str]:
    """One sentence per reason the move of main to candidate is refused, [] when it may go; moves and writes nothing."""
    revisions = f"{main}..{candidate}"
    commits = set(out(ports, team.repo, "rev-list", revisions).splitlines())
    changes, wos, refusals = _published_range(ports, team, commits)
    for finding in all_findings(team, ports=ports):
        if finding.get("state") != "open":
            continue
        if (
            finding.get("commit") in commits
            or not commits.isdisjoint(finding.get("commits", ()))
            or finding.get("change_id") in changes
            or not wos.isdisjoint(finding.get("wos", ()))
        ):
            if reason := _reason(finding, revisions):
                refusals.append(reason)
    return refusals
