"""The team's idle mode: what the loop does with a session once it is idle after the 70% prompt.

Read from the team manifest (ctx.manifest), its `[v2] idle_mode`. "clear" means the loop clears an idle staff
session (or ends a lane) once its /start-clean handoff is filed; anything else means compact. Unset means
compact, so a team that sets nothing keeps today's text. The loop reads the same key for its own idle handling
(set idle-exit); the hook reads it only to name the right handoff in its text.
"""
from dan.hooks.zone_guard.manifest_table import manifest_table


def idle_mode(ctx) -> str:
    """ "clear" when the manifest's [v2] idle_mode is exactly "clear"; otherwise "compact", including when the
    manifest is missing, unreadable, unparsable, not UTF-8 or nested too deep, or [v2] is not a table."""
    v2 = manifest_table(ctx).get("v2")
    return "clear" if isinstance(v2, dict) and v2.get("idle_mode") == "clear" else "compact"
