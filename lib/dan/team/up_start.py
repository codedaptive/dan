"""Start one session for up or launch, waiting while another start holds it."""
from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from dan.policy.start_held import start_held

UP_POLL_S = 1

if TYPE_CHECKING:
    from dan.ports.clock import Clock


def up_start(clock: Clock, rt, s, st: dict, resume: bool,
             seats: Callable[[dict], dict[str, tuple[str, str | None, int]]]) -> bool:
    """Poll the team's recorded runs until each holder has turned or its stagger has elapsed.
    A halt or a concurrent start of this seat cancels the start."""
    obs = None
    while not (halted := rt.team.halted()) and (holder := start_held(st, s.key, clock.now())):
        if obs is None:
            ago = max(0, int(clock.now() - st[holder]["starting_at"]))
            rt.log(f"start {s.display} waits: {holder} started {ago}s ago and has not shown its first turn")
        clock.sleep(UP_POLL_S)
        _reload(rt, st)
        obs = seats(st)
        for key, (_, _, turn) in obs.items():
            if turn > 0:
                st[key]["first_turn_seen"] = True
    if halted:
        rt.log(f"start {s.display} not made: the team is HALTED")
        return False
    if obs is not None and (status := obs[s.key][0]) != "absent":
        rt.log(f"start {s.display} not made: already running ({status})")
        return False
    return rt.start(s, st, resume=resume, reason="up")


def _reload(rt, st: dict) -> None:
    seen = {k: rec["address"] for k, rec in st.items() if rec.get("first_turn_seen") and rec.get("address")}
    st.update(rt.team.load_state())
    for k, address in seen.items():
        if st[k].get("address") == address:
            st[k]["first_turn_seen"] = True
