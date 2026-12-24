"""Reviewed for landing reviews."""
import json

from dan.landing.landing.workspace import Lock
from dan.landing.review.publications import change_reviewed
from dan.landing.shared.commands import die, now
from dan.paths.env_name import env_name
from dan.ports.landing import LandingPorts
from dan.timefmt.stamp import stamp

from .features import owners
from .records import (
    feature_of,
    guard_name,
    landed_rec,
    load_feature,
    review_path,
    save_feature,
)
from .verdicts import stage3_verdict


def review_refusal(team, wo: str, *, ports: LandingPorts) -> str | None:
    """The one line that says why a reviewer has nothing to record on `wo`, naming the state it is in: landed, sent
    back and not queued again, or a member of a set whose verdict is held; None when it is in none of them."""
    if rec := landed_rec(team, wo, ports=ports):
        return (f"{wo} landed at {rec.get('landed_at') or 'an unrecorded time'}: file the finding against the landed "
                f"work with finding {feature_of(rec)} --wo {wo}")
    p = review_path(team, wo)
    row = json.loads(ports.files.read_text(p)) if ports.files.exists(p) else {}
    if row.get("state") == "findings":
        # A row sent back before sent_back was recorded: its file's mtime is the nearest record of when it went back.
        at = row.get("sent_back") or stamp(ports.files.info(p).mtime)
        return f"{wo} was sent back at {at} and has not been queued again: nothing to record"
    if row.get("with") and row.get("state") != "pending":
        return (f"{wo} is a member of the set {' + '.join([wo, *(o['wo'] for o in row['with'])])}, "
                "which holds its verdict already")
    return None


def recorded_pass(team, row: dict, reviewer: str, *, ports: LandingPorts) -> bool:
    """`reviewer` passed this Stage 3 row at its current tip, it was not sent back, and the work has not landed."""
    return (row.get("stage") == 3 and row.get("state") != "findings" and row["reviewers"].get(reviewer) == "pass"
            and row["tip"] in row.get("seen", {}).get(reviewer, []) and not landed_rec(team, row["wo"], ports=ports))


def guard_reviewed(team, name: str, reviewer: str, *, ports: LandingPorts) -> None:
    """Accept a pending Stage 3 verdict, or the guard's per-zone move-over backlog verdict. A pass this reviewer
    already recorded at the row's tip (recorded_pass) is answered as recorded and writes nothing; anything
    else is refused, with review_refusal's line when it has one."""
    with Lock(ports, team):
        p = review_path(team, name)
        row = json.loads(ports.files.read_text(p)) if ports.files.exists(p) else {}
        if row.get("stage") == 3 and row.get("state") == "pending" and row["reviewers"].get(reviewer) == "pending":
            stage3_verdict(team, p, row, reviewer, ports=ports)
            return
        guard = guard_name(team)
        if reviewer == guard and name.startswith("backlog-") and row.get("state") == "pending" and "to" in row:
            row.update(state="reviewed", reviewed_at=row["to"], by=reviewer, time=now(ports))
            ports.files.write_text(p, json.dumps(row, indent=1) + "\n")
            print(f"{name}: reviewed at {row['to']} by {reviewer}")
            return
        if recorded_pass(team, row, reviewer, ports=ports):
            print(f"{name}: pass by {reviewer} already recorded at {row['tip'][:10]}; nothing to record")
            return
        die(ports, review_refusal(team, name, ports=ports) or f"{name} is not waiting for a Stage 3 review by {reviewer}")


def cmd_reviewed(team, a, *, ports: LandingPorts):
    """Stage 3 reviewers finish work orders; the guard finishes backlogs; feature owners finish rounds. Under [land] v55
    a reviewer after publish records its review of a published change (change_reviewed)."""
    if team.v55:
        return change_reviewed(ports, team, a)
    me = ports.session or die(ports, f"set {env_name('CODETEAM_SESSION')} to your session name")
    p = review_path(team, a.feature)
    row = json.loads(ports.files.read_text(p)) if ports.files.exists(p) else {}
    if me == guard_name(team) or (row.get("stage") == 3 and me in row["reviewers"]):
        guard_reviewed(team, a.feature, me, ports=ports)
        return
    if me not in owners(team):
        die(ports, f"{me} is not a feature reviewer")
    with Lock(ports, team):
        fr = load_feature(team, a.feature, ports=ports)
        if not fr["rounds"]:
            die(ports, f"feature {a.feature} has no review round")
        rnd = fr["rounds"][-1]
        rnd["reviewed"][me] = now(ports)
        save_feature(team, fr, ports=ports)
    print(f"feature {a.feature} round {rnd['n']}: reviewed by {me}")
