def save_push_on(team) -> bool:
    return bool(getattr(team, "save_push", False))
