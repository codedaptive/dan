"""squash_source: the source commit of a squash commit."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from dan.landing.folders.guards import jj_failures, require_v55
from dan.landing.shared.commands import REFUSED, die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def squash_source(parents: list[str], message: list[str]) -> str:
    """The squash's source from its parents and message lines: its `Wuji-Squash-Of:` trailer, else (a merge) its
    second parent; ValueError when it has neither."""
    source = next(
        (line.removeprefix("Wuji-Squash-Of:").strip() for line in message if line.startswith("Wuji-Squash-Of:")), None
    ) or (parents[1] if len(parents) > 1 else None)
    if source is None:
        raise ValueError("it has no Wuji-Squash-Of trailer and is not a merge")
    return source


def request_squashes(ports: LandingPorts, team: Team) -> list[tuple[str, str, str]]:
    """Each request squash at refs/wuji/request-squash/<zone>/rwt-<request> (the name wo-cut registers the request
    under with Wuji) as (its `docs:<request>` key, its zone, its commit), in ref order, read with git in team.repo."""
    refs = ports.history_git(
        ["for-each-ref", "--format=%(refname) %(objectname)", "refs/wuji/request-squash/"], team.repo
    ).stdout
    found = []
    for line in refs.splitlines():
        ref, commit = line.split()
        zone, _, request = ref.removeprefix("refs/wuji/request-squash/").rpartition("/")
        found.append((f"docs:{request.removeprefix('rwt-')}", zone, commit))
    return found


def request_squash_ref(ports: LandingPorts, team: Team, key: str) -> tuple[str, str, str] | None:
    """For a `docs:<request>` key, its request squash (request_squashes) as (its zone, its commit, its change ID: the
    commit's Wuji-Change-Id trailer); None for any other key or when there is no such ref."""
    if not key.startswith("docs:"):
        return None
    for found, zone, commit in request_squashes(ports, team):
        if found == key:
            trailer = ports.history_git(
                ["log", "-1", "--format=%(trailers:key=Wuji-Change-Id,valueonly)", commit], team.repo
            )
            return zone, commit, trailer.stdout.strip()
    return None


def _request_subjects(ports: LandingPorts, repo: Path, base: str, source: str) -> list[str]:
    merges = ports.history_git(["rev-list", "--merges", "--parents", f"{base}..{source}"], repo)
    sides = [side for line in merges.stdout.splitlines() for side in line.split()[2:]]
    return ports.history_git(
        ["log", "--no-merges", "--format=%s", source, "--not", base, *sides], repo
    ).stdout.splitlines()


def cmd_docs_land(ports: LandingPorts, team: Team, a: object) -> None:
    """Squash the staff-as-orc request a.wo alone under the name wo-cut registered it with Wuji, its record's
    workspace (`ccwuji squash orc --only rwt-<wo>`), under zone/orc's ZIT lock, and approve it under the key
    `docs:<wo>` by the docs-seat rule (docs_seat_squash), which saves the approval, prints it and sends the builder
    READY. Before that approval the docs queue notes the squash's change id with a.job, the docs-next job id the
    seat passed as --job (note_docs_land; a failure is one stderr line). Exit 5 before any ccwuji call unless a.wo is a staff-as-orc cut (zone orc, no goal and no done); exit 5
    after withdrawing the request's squash (`ccwuji withdraw orc --only rwt-<wo>`) and dropping any `docs:<wo>`
    approval (drop_approval) when the rule refuses it; exit 5
    with nothing approved or withdrawn when the request's squash moved before its approval; exit 1 for a ccwuji
    refusal."""
    from dan.landing.approval.storage import drop_approval

    require_v55(ports, "docs-land", team)
    rec = team.wo(a.wo)
    if rec.get("zone") != "orc" or rec.get("goal") or rec.get("done"):
        die(ports, f"docs-land {a.wo}: not a staff-as-orc cut (zone orc with no goal and no done)", REFUSED)
    what = f"docs-land {a.wo}"
    with jj_failures(ports, what):
        with ports.workflow.zit_lock(team.repo, "zone/orc"):
            answer = ports.workflow.codeteam_ccwuji(
                ["squash", "orc", "--only", rec["workspace"], f"--message=docs: land {a.wo}"], team.repo
            )
            if answer.get("outcome") == "nothing-to-squash":
                die(ports, f"{what}: nothing to land: origin already holds the request's work", REFUSED)
            made = SimpleNamespace(change_id=answer["change_id"], commit_id=answer["commit"])
            parents, message = ports.commit_header(team.repo, made.commit_id)
            source = squash_source(parents, message)
            subjects = _request_subjects(ports, team.repo, rec.get("zone_boundary") or parents[0], source)
        ports.output(f"squash {made.change_id} {made.commit_id}")
        try:
            ports.docs_queue().note_docs_land(team.root, made.change_id, getattr(a, "job", None))
        except Exception as e:
            ports.error(f"docs-land {a.wo}: job not noted for the docs review: {e}")
        if ports.docs_seat_squash(team, f"docs:{a.wo}", subjects, made):
            return
        with ports.workflow.zit_lock(team.repo, "zone/orc"):
            ports.workflow.codeteam_ccwuji(["withdraw", "orc", "--only", rec["workspace"]], team.repo)
            drop_approval(ports, team, f"docs:{a.wo}")
    die(ports,
        f"{what}: withdrawn, not approved: each commit must be `docs: follow squash ...`, the squash "
        "comment-only, and it must merge onto integration cleanly",
        REFUSED,
    )
