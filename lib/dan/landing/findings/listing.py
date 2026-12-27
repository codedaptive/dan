from __future__ import annotations

from dan.landing.findings.raiser_name import raiser_name
from dan.landing.review.publications import published_change
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def findings_key(ports: LandingPorts, team: Team, key: str | None) -> str | None:
    """The findings file a named key reads: a published change's full ID when key is that ID or a unique prefix of
    it; otherwise (a feature, validation, no key) the key as given."""
    if not key:
        return key
    row = published_change(ports, team, key)
    return row["change_id"] if row else key


def filtered_findings(items: list[dict], a) -> list[dict]:
    """items with only the open ones under --open and only the zone's under --zone."""
    return [x for x in items if (not a.open or x["state"] == "open") and (not a.zone or x["zone"] == a.zone)]


def print_findings(ports: LandingPorts, items: list[dict], held: list[dict]) -> None:
    """One line per finding, then one per sent-back finding; "no findings" when there are neither."""
    for x in items:
        ports.output(finding_line(x))
    for h in held:
        ports.output(
            f"sent-back {h['change_id']} at {h['commit_id'][:12]}  sev {h['severity']}  zone {h['zone']}  "
            f"{h['where']}: {h['what'][:100]}"
        )
    if not items and not held:
        ports.output("no findings")


def finding_line(x: dict) -> str:
    """A finding as one line: a finding on a published change names the change, any other its work orders."""
    about = f"change {x['change_id'][:12]}" if x.get("change_id") else f"wos {','.join(x['wos'])}"
    return (
        f"{x['id']}  {x['state']}  sev {x['severity']} {x['kind']}  zone {x['zone']}  {about}  "
        f"by {'+'.join(map(raiser_name, [x['by'], *x['also']]))}  {raiser_name(x['where'])}: {x['what'][:100]}"
        + (f"  fixed by {x['fixed_by']}" if x.get("fixed_by") else "")
    )
