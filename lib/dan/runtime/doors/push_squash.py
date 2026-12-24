import sys
from collections.abc import Callable
from pathlib import Path

from dan.ports.session import RuntimePorts
from dan.runtime.doors.squash import carried_trailers, originals, push_range, squash_message
from dan.runtime.git import git


def push_squash(ports: RuntimePorts, wt: str | Path, target: str, lane: str, feature: str, message: str,
                untested: str | None, onto: Callable[[str], str | None], pull_down: str) -> str:
    rng = push_range(ports, wt, target, lane)
    body = originals(ports, wt, rng)
    trailers = [f"Feature: {feature}", f"Lane: {lane}"]
    if untested:
        trailers.append(f"Untested: {' '.join(untested.split())}")
    trailers.extend(carried_trailers(ports, wt, rng))
    new = onto(squash_message(message, body, trailers))
    if new is None:
        sys.exit(f"{target} has moved since your last pull-down. Run:\n  {pull_down} {lane}")
    git(ports, wt, "merge", "--no-edit", "-q", target)
    return new
