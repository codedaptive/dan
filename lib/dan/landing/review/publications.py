from __future__ import annotations

from dan.landing.land_files import REVIEWED_FILE
from dan.paths.env_name import env_name
from dan.paths.landing import PUBLISHED_FILE
from dan.landing.records.lines import append_row, read_rows
from dan.landing.review.features import owners, ra
from dan.landing.shared.commands import die, now
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def published_change(ports: LandingPorts, team: Team, key: str) -> dict | None:
    """The PUBLISHED_FILE row of the change whose ID is key or starts with it; the last row when that change was
    published more than once. None when no published change matches; dies when key starts two different change IDs."""
    rows = [row for row in published_rows(ports, team) if row["change_id"].startswith(key)]
    ids = sorted({row["change_id"] for row in rows})
    if len(ids) > 1:
        die(ports, f"{key}: ambiguous, it starts the published changes {', '.join(ids)}; give more of the change ID")
    return rows[-1] if rows else None


def published_landed(ports: LandingPorts, team: Team, change_id: str) -> str:
    """The landed commit (a row's `landed`, else its commit) of the PUBLISHED_FILE rows whose change ID is change_id
    exactly. Dies (exit 5) naming change_id and the landed commits found when there is not exactly one."""
    landed = list(dict.fromkeys(
        row.get("landed", row["commit"]) for row in published_rows(ports, team) if row["change_id"] == change_id
    ))
    if len(landed) != 1:
        found = f": {', '.join(landed)}" if landed else ""
        die(ports, f"{change_id}: the published rows name {len(landed)} landed commits, not one{found}")
    return landed[0]


def published_rows(ports: LandingPorts, team: Team) -> list[dict]:
    """PUBLISHED_FILE's rows in publish order: {time, commit, change_id, zone, landed}, wos (the work orders of its
    squash: from the Wuji-Request or Request lines of the squash's source commits; absent when not read), and no_build for a landing published without G7 (a
    comment-only squash). A row without `landed` counts as landed at its commit."""
    path = team.dir / PUBLISHED_FILE
    return read_rows(ports.files, path) if is_file(path, ports=ports) else []


def published_zone(ports: LandingPorts, team: Team, C: str) -> str | None:
    """The zone whose squash the publish of C put on base, from PUBLISHED_FILE; None when C is not a publish or when
    several rows (a batch) share C, since the commit alone does not say which member's squash broke it."""
    zones = [row["zone"] for row in published_rows(ports, team) if row["commit"] == C]
    return zones[0] if len(zones) == 1 else None


def ask_review(ports: LandingPorts, team: Team, rec: dict, base: str, target: str) -> None:
    """After a publish (SPEC v5.5 §9 step 6, R-36): when [review_after] is enabled, one REQUEST to each reviewer after
    publish (owners) to read the change at target, with the commands to read it and to file findings on it. The read
    command is `git diff <c>^ <c>` with c the record's review_commit when it has one (a batch member's own squash
    commit), else target; on a team that runs ccjin the finding command also names --receipt <id>|none
    (SPEC-tatertot-stage5 §5.3). Nothing waits for the review. The publish has happened, so this never raises (S-29 item
    4): any error, the settings and owners reads included, is one stderr line and a landed.log row, and a failure to
    write that row is dropped."""
    change = rec["change_id"]
    try:
        if not ra(team)["enabled"]:
            return
        m = f"codeteam-land {team.manifest}"
        rc = rec.get("review_commit", target)
        text = (
            f"REVIEW {change} | zone {rec['zone']} | on {base} at {target}. Read it: "
            f"git -C {team.repo} diff {rc}^ {rc}; {m} layers --change {change}; {m} findings {change}. "
            f"File each finding: {m} finding {change} --zone {rec['zone']} --where <file:line> --severity 1|2|3 "
            f"--kind <kind> --what <text> [--belongs <where>], or agree with one already filed: "
            f"{m} finding {change} --same-as <fid>. Done: {m} reviewed {change}. Nothing waits for this review."
        )
        for owner in owners(team):
            team.notify(owner, "REQUEST", text)
    except Exception as e:
        ports.error(f"ask for review of {change} not sent: {e}")
        try:
            team.log({"time": now(ports), "change_id": change, "result": "review ask not sent", "error": str(e)})
        except Exception:
            pass


def change_reviewed(ports: LandingPorts, team: Team, a) -> None:
    """reviewed under [land] v55: a reviewer after publish (owners) records that it has read the published change
    a.feature (its ID or a unique prefix) as one REVIEWED_FILE row. Nothing waits for the row."""
    me = ports.session or die(ports, f"set {env_name('CODETEAM_SESSION')} to your session name")
    if me not in owners(team):
        die(ports, f"{me} is not a reviewer after publish")
    row = published_change(ports, team, a.feature) or die(ports, f"{a.feature}: not a published change")
    append_row(ports.files, team.dir / REVIEWED_FILE, {"time": now(ports), "change_id": row["change_id"], "by": me})
    ports.output(f"{row['change_id']}: reviewed by {me}")
