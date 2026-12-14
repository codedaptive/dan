"""Whether this session is a charter seat: the orchestrator or a designer, the sessions the product's charter is
shown to again after a compaction (mode_start).

The orchestrator is ORC_ZONE; a designer is what designer_seat says.
"""

from dan.hooks.zone_guard.designer_seat import designer_seat


def charter_seat(ctx) -> bool:
    """True for the orchestrator (ORC_ZONE) or a designer (designer_seat); False otherwise."""
    return ctx.ORC_ZONE or designer_seat(ctx)
