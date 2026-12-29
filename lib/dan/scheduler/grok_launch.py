"""A Grok seat's launch, prepared before the seat has a pane."""
from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from dan.model.harness import Harness
from dan.model.team import Session

from .native_prepare import native_prepare

if TYPE_CHECKING:
    from .runtime import Runtime


def grok_launch(rt: Runtime, s: Session, pilot_binary: Callable[..., str],
                launch_argv: Callable[..., list[str]]) -> Callable[[str | None, str], tuple[list[str], str, dict]]:
    """Return the seat's command builder: (resume id, first prompt) to (argv, session id, the owed model check), a
    fresh session's id set up front. Raises ValueError when the seat must not start."""
    target, check, argv = native_prepare(rt, s, Harness.GROK, pilot_binary, launch_argv)
    try:
        role = rt.files.read_text(target.role)
    except OSError as exc:
        raise ValueError(f"grok-unavailable: role-unreadable: {exc}") from exc

    def command(resume_sid: str | None, prompt: str) -> tuple[list[str], str, dict]:
        sid = resume_sid or str(rt.clock.new_sid())
        new = [] if resume_sid else ["-s", sid]
        return [*argv(resume_sid), *new, f"--rules={role}", prompt], sid, check

    return command
