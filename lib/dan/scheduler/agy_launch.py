"""An agy seat's launch, prepared before the seat has a pane."""
from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from dan.model.harness import Harness
from dan.model.team import Session

from .native_prepare import native_prepare

if TYPE_CHECKING:
    from .runtime import Runtime


def agy_launch(rt: Runtime, s: Session, pilot_binary: Callable[..., str],
               launch_argv: Callable[..., list[str]]
               ) -> Callable[[str | None, str], tuple[list[str], str | None, dict]]:
    """Return the seat's command builder: (resume id, first prompt) to (argv, the id it can be resumed by, the owed
    model check). agy has no system-prompt flag, so the prompt names the role file. agy chooses a fresh
    conversation's id itself and writes it to this launch's own log."""
    target, check, argv = native_prepare(rt, s, Harness.AGY, pilot_binary, launch_argv)

    def command(resume_sid: str | None, prompt: str) -> tuple[list[str], str | None, dict]:
        log = str(rt.team.dir / "launch" / f"{s.key}.{rt.clock.new_sid()}.agy.log")
        first = f"Your role file is {target.role}: read it first and follow it.\n\n{prompt}"
        return [*argv(resume_sid), "--log-file", log, "-i", first], resume_sid, {**check, "log": log}

    return command
