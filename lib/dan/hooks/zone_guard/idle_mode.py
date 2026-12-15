"""Compaction instructions for herdr and the legacy idle-mode brief."""
from dan.hooks.zone_guard.manifest_table import manifest_table


TURN_END_STEPS = ("End your turn. The loop types /compact at that turn end, even with leads running, "
                  "then sends the resume line when compaction finishes. Mail waits until you resume. "
                  "Do not run the commands yourself.")


def idle_mode(ctx) -> str:
    """ "clear" when the manifest's [v2] idle_mode is exactly "clear"; otherwise "compact", including when the
    manifest is missing, unreadable, unparsable, not UTF-8 or nested too deep, or [v2] is not a table."""
    v2 = manifest_table(ctx).get("v2")
    return "clear" if isinstance(v2, dict) and v2.get("idle_mode") == "clear" else "compact"
