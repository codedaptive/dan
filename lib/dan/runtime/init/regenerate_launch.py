from __future__ import annotations

from dan.manifest.harness_of import harness_of
from dan.model.model_refused import ModelRefused
from dan.ports.session import Session
from dan.runtime.launch import Launch
from dan.runtime.output import Output
from dan.runtime.scripts import Scripts


def regenerate_launch(session: Session, t, team: dict, sessions: dict) -> None:
    for n in [*t.staff(), *team["lanes"]]:
        harness = harness_of(t.m, n)
        if harness != "claude":
            Output.warn(session, f"launch {n}: {harness.capitalize()} seat, no launch script written")
            continue
        cwd, display, agent, role, mode, model = Launch.launch_target(session, t, team, n)
        try:
            path = Scripts.write_launch_script(
                session, t, n, cwd, display, agent, role, mode, model, sessions[n]["id"], False, recover=False
            )
        except ModelRefused as error:
            Output.warn(session, str(error))
            continue
        Output.say_line(session, f"launch {n}: wrote {path}")
