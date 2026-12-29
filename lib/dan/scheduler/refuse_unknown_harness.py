"""A seat whose manifest names no known harness."""
from __future__ import annotations

from typing import TYPE_CHECKING

from dan.model.harness import Harness
from dan.model.team import Session
from dan.team.team_seat_model import seat_model

from .refuse_codex_launch import refuse_codex_launch

if TYPE_CHECKING:
    from .runtime import Runtime


def refuse_unknown_harness(rt: Runtime, s: Session, rec: dict, found: str) -> None:
    target = rt.team.ports.seats.launch_target(rt.team.team_json(), s.key)
    refuse_codex_launch(
        rt, s, rec, f"unknown-harness: model {seat_model(rt.team, s, target.model)}: {found}: "
                    f"rule harness is one of {', '.join(Harness)}", "launch")
