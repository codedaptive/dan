from dan.model.team_memory_error import TeamMemoryError


def require_repo_handoff(central: bool) -> None:
    if central:
        raise TeamMemoryError("central memory holds no handoffs")
