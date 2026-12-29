"""The screen readers for a seat's app."""
from dan.model.team import Session
from dan.ports.scheduler import Screen
from dan.manifest.harness_of import harness_of

from .codex_reader import CodexReader


def screen_for_seat(rt, s: Session) -> tuple[Screen, CodexReader | None]:
    """The seat's readers, then the same object again when the manifest makes it a Codex seat, else None."""
    if harness_of(rt.team.data.manifest, s.key) != "codex":
        return rt.ports.screen, None
    if rt.codex_screen is None:
        raise RuntimeError(f"{s.display} is a Codex seat and this runtime has no Codex screen reader")
    return rt.codex_screen, rt.codex_screen
