from __future__ import annotations

from collections.abc import Callable
from functools import cache

from dan.landing.shared.commands import git, out
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def stage6_target(ports: LandingPorts, team: Team) -> str:
    """The commit validation tests next is the base's tip."""
    return out(ports, team.repo, "rev-parse", team.m.get("base", "main"))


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
