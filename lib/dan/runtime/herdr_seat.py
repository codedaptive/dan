from __future__ import annotations

from collections.abc import Callable, Mapping
from functools import partial

from dan.ports.scheduler import Screen

from .idle_seat import IdleSeat


def herdr_seat(log: Callable[[str], None], h, t, product: str, agent: dict,
               seat_screen: Callable[[Mapping, str], Screen]) -> IdleSeat | None:
    """The seat in agent's herdr pane, with the screen of the session that answers to its name; a name no session
    answers to gets its team's default screen. None, with a log line, when the harness is unknown."""
    name = agent["name"]
    s = t.managed(name)
    try:
        screen = seat_screen(t.data.manifest, s.key if s else name)
    except ValueError as e:
        log(f"{name}: {e}")
        return None
    return IdleSeat(name, agent.get("completion_seq"), partial(h.agent_screen, name, lines=40),
                    partial(h.agent_prompt, name), screen, product)
