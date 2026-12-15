"""Rereview for landing reviews."""
import datetime as dt

from dan.landing.shared.commands import GATE, die
from dan.ports.landing import LandingPorts
from dan.review.findings import finding_holds

from .findings import all_findings
from .history import commit_times, own_commits, partner_tips
from .records import guard_name


def stage3_reviewers(team) -> list[str]:
    """The guard alone. Perkins reviews landed work when his orchestrator asks, not in Stage 3 or the feature rounds
    (rule 12, D561)."""
    return [guard_name(team)]


def fix_answered(team, finding: dict, rec: dict, members: list[dict], *, ports: LandingPorts) -> bool:
    """A work order of the landing set that names the finding with --fixes has its own commit made after the finding.
    A --with partner's commit counts only where the finding's reviewers are Stage 3 reviewers, who see the partner's
    commits with the set (D365, Orc-Aimodel #4009: a test fix carried in data's work order, tests/ being data's wall)."""
    try:
        when = dt.datetime.fromisoformat(finding["time"]).timestamp()
    except (KeyError, TypeError, ValueError):
        return False
    for member in members:
        if finding["id"] not in (member.get("fixes") or []):
            continue
        commits = own_commits(team, member["tip"], partner_tips(member, members), [], ports=ports)
        later = [c for c, t in commit_times(team, commits, ports=ports).items() if t > when]
        if not later:
            continue
        if member["wo"] == rec["wo"]:
            return True
        reviewers = set(stage3_reviewers(team))
        if {finding.get("by"), *finding.get("also", [])} <= reviewers:
            return True
    return False


def open_holding_findings(team, wo: str, *, ports: LandingPorts) -> list[dict]:
    """The open findings on wo that hold it. Findings dropped with finding-drop (judged not real) hold nothing: with no
    finding on the work order still open, it lands as it is (Orc-Tessera #3816, Orc-Aimodel #3813). Nor does a
    security finding (rule 12, D552)."""
    return [f for f in all_findings(team, ports=ports) if wo in f.get("wos", []) and f["state"] == "open" and finding_holds(f)]


def commits_after_findings(team, rec: dict, previous: dict, reviewer: str,
                           members: list[dict] | None, *, ports: LandingPorts) -> list[str]:
    """The commits a reviewer whose findings sent rec back sees again when it has seen every commit since: [] when
    nothing holds rec any more; dies (GATE) while a finding that holds is open with no fix committed after it."""
    found = open_holding_findings(team, rec["wo"], ports=ports)
    if not found:
        return []
    if previous.get("tip") and previous["tip"] != rec["tip"]:
        # Only a merge since the findings (wo-pull brought promoted work that fixes them): the reviewer sees the work
        # order's own commits again at the new tip (Orc-Moot #3871).
        new = own_commits(team, rec["tip"], partner_tips(rec, members), [], ports=ports)
        if new:
            return new
    # A finding the set claims with --fixes and answered with a later commit holds nothing: the reviewer has seen this
    # work order's commits, and reviews a partner's with the set (D365, Orc-Aimodel #4009).
    ids = [f["id"] for f in found if not fix_answered(team, f, rec, members or [rec], ports=ports)]
    if ids:
        die(ports, f"{rec['wo']}: nothing committed since findings by {reviewer}: {', '.join(ids)}. A fix committed "
            "after a finding, in this work order or a --with partner, counts when land names it with --fixes", GATE)
    return []


def reviewer_ranges(team, rec: dict, previous: dict, want: list[str],
                    members: list[dict] | None = None, *, ports: LandingPorts) -> dict[str, list[str]]:
    """Each reviewer's unseen commits of the work order. `members` is its landing set (itself alone by default)."""
    ranges = {}
    tips = partner_tips(rec, members)
    for reviewer in want:
        new = own_commits(team, rec["tip"], tips, previous.get("seen", {}).get(reviewer, []), ports=ports)
        had_findings = previous.get("reviewers", {}).get(reviewer) == "findings"
        if had_findings and not new:
            new = commits_after_findings(team, rec, previous, reviewer, members, ports=ports)
        if not new:
            continue
        ranges[reviewer] = new
    return ranges
