from __future__ import annotations

from collections.abc import Callable
from functools import cache

from dan.landing.landing.workspace import Lock
from dan.landing.recheck.journal import read_recheck
from dan.landing.review.records import set_inner_commits
from dan.landing.shared.commands import git, out
from dan.landing.shared.migration import move_tip
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

from .history import rechecked_commit


def stage6_target(ports: LandingPorts, team: Team) -> str | None:
    """The commit validation tests next: under [land] v55 the base's tip (each publish moves it, §10); otherwise the
    newest landing commit no pending recheck holds."""
    if team.v55:
        return out(ports, team.repo, "rev-parse", team.m.get("base", "main"))
    # Migration holds this lock through the move record, refs and recheck line; read them as one snapshot.
    with Lock(ports, team):
        T = move_tip(ports, team)
        rows = read_recheck(team, ports=ports)
        commits = out(ports, team.repo, "rev-list", "--first-parent", team.landing).splitlines()
        move = next((row for row in rows if row.get("move") is True), None)
        if T is not None and (move is None or "done" not in move):
            return None
        try:
            return rechecked_commit(commits, [row["M"] for row in rows if "done" not in row], T, ancestry(ports, team),
                                    set_inner_commits(team, ports=ports))
        except PromotionRefused as ex:
            # Undecidable ancestry holds validation; raised, it would end the runner and launchd would loop it.
            ports.diagnostic(f"Stage 6 holds: {ex}", flush=True)
            return None


class PromotionRefused(Exception):
    """A Stage 7 refusal reason for the runner to log or the CLI to report."""


def ancestry(ports: LandingPorts, team: Team) -> Callable[[str, str], bool]:
    # Cache repeated comparisons within this gate; an indeterminate git result must not admit a candidate.
    @cache
    def is_ancestor(a: str, b: str) -> bool:
        result = git(ports, team.repo, "merge-base", "--is-ancestor", a, b, check=False)
        if result.returncode not in (0, 1):
            raise PromotionRefused(f"cannot determine git ancestry of {a} and {b} (exit {result.returncode})")
        return result.returncode == 0

    return is_ancestor
