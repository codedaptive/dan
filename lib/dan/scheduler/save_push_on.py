def save_push_on(rt) -> bool:
    return bool(getattr(rt.team, "save_push", False))
