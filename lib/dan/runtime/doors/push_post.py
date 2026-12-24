from collections.abc import Callable

from dan.ports.session import Session
from dan.runtime.doors.accept import start_sweep
from dan.runtime.doors.post_pushed import post_pushed


def push_post(session: Session, t, team: dict, lane: str, feature: str, target: str, sha: str,
              message: str, warm: Callable[[], None]) -> None:
    post_pushed(session, t, team, lane, feature, sha, message)
    start_sweep(session.ports, t, lane)
    warm()
    print(f"pushed feature {feature} to {target} as {sha}", file=session.ports.stdout())
