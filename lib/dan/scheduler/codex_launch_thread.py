from __future__ import annotations

from typing import TYPE_CHECKING

from .codex_thread_id import codex_thread_id
from .prepare_point import launch_context

if TYPE_CHECKING:
    from .runtime import Runtime


def codex_launch_thread(rt: Runtime, key: str, rec: dict) -> tuple[dict[str, str], str | None, bool]:
    """A Codex seat's launch context, its recorded thread, and whether its first mail is still to be typed."""
    ctx = launch_context(rt.files, rt.team.dir / "launch" / f"{key}.sh")
    thread = codex_thread_id(rt.files, ctx, key)
    return ctx, thread, not thread and not rec.get("first_mail_typed")
