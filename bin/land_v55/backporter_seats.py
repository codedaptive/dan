from __future__ import annotations


def backporter_seats(team: Team) -> list[str]:
    """The team's publisher seats (SPEC v5.5 §12, "The publisher's step is code"): the names of the manifest's
    [[assistants]] whose role, defaulting to the name, is backporter in any case, as bin/codeteam decides who ships
    the base (base_recipients, which also requires the seat to be managed)."""
    return [seat["name"] for seat in team.m.get("assistants") or []
            if seat.get("role", seat["name"]).lower() == "backporter"]
