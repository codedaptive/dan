"""Whether a session's missing-agent check (check_agents) is due."""


def agents_check_due(rec: dict, status: str | None, ready: tuple, held: bool) -> bool:
    """A ready, unheld session whose start's first turn has shown and that is not yet checked."""
    return bool(rec.get("starting_at") and rec.get("first_turn_seen") and status in ready and not held
                and rec.get("agents_checked") != rec["starting_at"])
