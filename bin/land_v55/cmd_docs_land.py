"""cmd_docs_land: squash the docs seat's request alone and approve it to land at once (SPEC v5.5 §26 step 3)."""
from __future__ import annotations

from types import SimpleNamespace

host: object


def _request_subjects(repo: Path, base: str, source: str) -> list[str]:
    merges = host.codeteam_jj._git(["rev-list", "--merges", "--parents", f"{base}..{source}"], repo)
    sides = [side for line in merges.stdout.splitlines() for side in line.split()[2:]]
    return host.codeteam_jj._git(["log", "--no-merges", "--format=%s", source, "--not", base, *sides],
                                 repo).stdout.splitlines()


def cmd_docs_land(team: Team, a: object) -> None:
    """Squash the staff-as-orc request a.wo alone (`ccwuji squash orc --only <wo>`) under zone/orc's ZIT lock and
    approve it under the key `docs:<wo>` by the docs-seat rule (docs_seat_squash), which saves the approval, prints
    it and sends the builder READY. Exit 5 before any ccwuji call unless a.wo is a staff-as-orc cut (zone orc, no goal
    and no done); exit 5 after withdrawing the request's squash (`ccwuji withdraw orc --only <wo>`) when the rule
    refuses it; exit 1 for a ccwuji refusal."""
    host.require_v55("docs-land", team)
    rec = team.wo(a.wo)
    if rec.get("zone") != "orc" or rec.get("goal") or rec.get("done"):
        host.die(f"docs-land {a.wo}: not a staff-as-orc cut (zone orc with no goal and no done)", host.REFUSED)
    what = f"docs-land {a.wo}"
    with host.jj_failures(what):
        with host.codeteam_jj.zit_lock(team.repo, "zone/orc"):
            answer = host.codeteam_jj.codeteam_ccwuji(
                ["squash", "orc", "--only", a.wo, f"--message=docs: land {a.wo}"], team.repo)
            if answer.get("outcome") == "nothing-to-squash":
                host.die(f"{what}: nothing to land: origin already holds the request's work", host.REFUSED)
            made = SimpleNamespace(change_id=answer["change_id"], commit_id=answer["commit"])
            parents, message = host.commit_header(team.repo, made.commit_id)
            source = host.squash_source(parents, message)
            subjects = _request_subjects(team.repo, rec.get("zone_boundary") or parents[0], source)
        print(f"squash {made.change_id} {made.commit_id}")
        if host.docs_seat_squash(team, f"docs:{a.wo}", subjects, made):
            return
        with host.codeteam_jj.zit_lock(team.repo, "zone/orc"):
            host.codeteam_jj.codeteam_ccwuji(["withdraw", "orc", "--only", a.wo], team.repo)
    host.die(f"{what}: withdrawn, not approved: each commit must be `docs: follow squash ...`, the squash "
             "comment-only, and it must merge onto integration cleanly", host.REFUSED)
