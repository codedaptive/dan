"""A native seat's route, availability and binary, settled before the seat has a pane."""
from __future__ import annotations

from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

from dan.model.harness import BrokenRule, Harness, Setting, resolve
from dan.model.team import LaunchTarget, Session
from dan.team.install import install_record
from dan.team.team_seat_model import seat_model

if TYPE_CHECKING:
    from .runtime import Runtime


def native_prepare(rt: Runtime, s: Session, harness: Harness, pilot_binary: Callable[..., str],
                   launch_argv: Callable[..., list[str]]
                   ) -> tuple[LaunchTarget, dict, Callable[[str | None], list[str]]]:
    """(launch target, the owed model check, resume id to argv). Raises ValueError when the seat must not start."""
    target = rt.team.ports.seats.launch_target(rt.team.team_json(), s.key)
    home = rt.ports.child_env().get("HOME")
    record_path = Path(home) / ".codeteam" / "install.toml" if home else ""
    model = seat_model(rt.team, s, target.model)
    grok_model = harness == Harness.GROK and model and model.lower().split("-")[0] == "grok"
    selection = resolve([Setting("seat", harness, model)], {"other": (Harness.GROK,)} if grok_model else {},
                        (harness,))
    if isinstance(selection, BrokenRule):
        raise ValueError(selection.reason)
    binary = pilot_binary(harness, record_path, files=rt.files, proc=rt.ports.proc, read_record=install_record)
    check = {"harness": harness, "model": selection.model, "binary": binary, "log": None, "passed": None}
    return target, check, partial(launch_argv, binary, str(s.cwd), selection)
