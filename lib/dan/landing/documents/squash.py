"""squash_source: the source commit of a squash commit."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from dan.landing.documents.docs_cut import docs_cut
from dan.landing.documents.request_squashes import request_squashes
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


def _request_subjects(ports: LandingPorts, repo: Path, bases: list[str], source: str) -> list[str]:
    merges = ports.history_git(["rev-list", "--merges", "--parents", source, "--not", *bases], repo)
    sides = [side for line in merges.stdout.splitlines() for side in line.split()[2:]]
    return ports.history_git(
        ["log", "--no-merges", "--format=%s", source, "--not", *bases, *sides], repo
    ).stdout.splitlines()


def cmd_docs_land(ports: LandingPorts, team: Team, a: object) -> None:
    from dan.landing.documents.withdraw_docs_request import withdraw_docs_request

    require_v55(ports, "docs-land", team)
    rec = team.wo(a.wo)
    if not docs_cut(rec):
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
            first = parents[0]
            boundary = rec.get("zone_boundary") or first
            unrelated = boundary != first and not ports.git_history.merge_bases(team.repo, boundary, first, first=True)
            if not unrelated:
                subjects = _request_subjects(ports, team.repo, list(dict.fromkeys([first, boundary])), source)
        if unrelated:
            refusal = f"zone boundary {boundary} shares no history with the squash's first parent {first}"
            withdraw_docs_request(ports, team, a.wo, made.change_id, made.commit_id, refusal, step=what)
            die(ports, f"{what}: withdrawn: {refusal}", REFUSED)
        ports.output(f"squash {made.change_id} {made.commit_id}")
        try:
            ports.docs_queue().note_docs_land(team.root, made.change_id, getattr(a, "job", None))
        except Exception as e:
            ports.error(f"docs-land {a.wo}: job not noted for the docs review: {e}")
        if ports.docs_seat_squash(team, f"docs:{a.wo}", subjects, made):
            return
        withdraw_docs_request(
            ports, team, a.wo, made.change_id, made.commit_id, "the docs-seat rule refused it", step=what
        )
    die(ports,
        f"{what}: withdrawn, not approved: each commit must be `docs: follow squash ...`, the squash "
        "comment-only, and it must merge onto integration cleanly",
        REFUSED,
    )
