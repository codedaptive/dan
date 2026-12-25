from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from dan.landing.documents.docs_seat_refusal import docs_seat_refusal
from dan.landing.documents.squash import squash_source
from dan.landing.folders.guards import jj_failures, require_landing
from dan.landing.landing.membership import approve_docs_seat
from dan.landing.moves.change_lock import change_lock
from dan.landing.shared.commands import REFUSED, die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def _request_subjects(ports: LandingPorts, repo: Path, base: str, source: str) -> list[str]:
    merges = ports.history_git(["rev-list", "--merges", "--parents", f"{base}..{source}"], repo)
    sides = [side for line in merges.stdout.splitlines() for side in line.split()[2:]]
    return ports.history_git(
        ["log", "--no-merges", "--format=%s", source, "--not", base, *sides], repo
    ).stdout.splitlines()


def cmd_docs_land(ports: LandingPorts, team: Team, a: object) -> None:
    """Squash the staff-as-orc request a.wo alone (`ccwuji squash orc --only <wo>`) under zone/orc's ZIT lock
    and, inside it, its change lock, and approve it under the key `docs:<wo>` by the docs-seat rule, which saves the
    approval, prints it and sends the builder READY. Before that approval the docs queue notes the squash's change id
    with a.job, the
    docs-next job id the seat passed as --job (note_docs_land; a failure is one stderr line). Exit 5 before any
    ccwuji call unless a.wo is a staff-as-orc cut (zone orc, no goal and no done); exit 5 after withdrawing the
    request's squash (`ccwuji withdraw orc --only <wo>`, under both locks again) when the rule
    refuses it; exit 1 for a ccwuji refusal."""
    require_landing(ports, "docs-land", team)
    rec = team.wo(a.wo)
    if rec.get("zone") != "orc" or rec.get("goal") or rec.get("done"):
        die(ports, f"docs-land {a.wo}: not a staff-as-orc cut (zone orc with no goal and no done)", REFUSED)
    what = f"docs-land {a.wo}"
    with jj_failures(ports, what):
        with ports.workflow.zit_lock(team.repo, "zone/orc"), change_lock(ports, team, "orc"):
            answer = ports.workflow.codeteam_ccwuji(
                ["squash", "orc", "--only", a.wo, f"--message=docs: land {a.wo}"], team.repo
            )
            if answer.get("outcome") == "nothing-to-squash":
                die(ports, f"{what}: nothing to land: origin already holds the request's work", REFUSED)
            made = SimpleNamespace(change_id=answer["change_id"], commit_id=answer["commit"])
            parents, message = ports.commit_header(team.repo, made.commit_id)
            source = squash_source(parents, message)
            subjects = _request_subjects(ports, team.repo, rec.get("zone_boundary") or parents[0], source)
        ports.output(f"squash {made.change_id} {made.commit_id}")
        try:
            ports.docs_queue().note_docs_land(team.root, made.change_id, a.job)
        except Exception as e:
            ports.error(f"docs-land {a.wo}: job not noted for the docs review: {e}")
        reason = docs_seat_refusal(ports, team, subjects, made)
        if reason is None:
            approve_docs_seat(ports, team, f"docs:{a.wo}", made)
            return
        with ports.workflow.zit_lock(team.repo, "zone/orc"), change_lock(ports, team, "orc"):
            ports.workflow.codeteam_ccwuji(["withdraw", "orc", "--only", a.wo], team.repo)
    die(ports, f"{what}: withdrawn, not approved: {reason}", REFUSED)
