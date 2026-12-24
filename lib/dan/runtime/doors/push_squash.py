import sys
from collections.abc import Callable

from dan.ports.session import RuntimePorts
from dan.runtime.doors.push_lane import PushLane
from dan.runtime.doors.squash import carried_trailers, originals, push_range, squash_message
from dan.runtime.git import git


def push_squash(ports: RuntimePorts, push: PushLane, message: str,
                untested: str | None, onto: Callable[[str], str | None], pull_down: str) -> str:
    rng = push_range(ports, push.wt, push.target, push.lane)
    body = originals(ports, push.wt, rng)
    trailers = [f"Feature: {push.feature}", f"Lane: {push.lane}"]
    if untested:
        trailers.append(f"Untested: {' '.join(untested.split())}")
    trailers.extend(carried_trailers(ports, push.wt, rng))
    new = onto(squash_message(message, body, trailers))
    if new is None:
        sys.exit(f"{push.target} has moved since your last pull-down. Run:\n  {pull_down} {push.lane}")
    git(ports, push.wt, "merge", "--no-edit", "-q", push.target)
    return new
