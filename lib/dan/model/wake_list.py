def wake_list(wakes: tuple[str, ...]) -> str:
    return f"Findings that wake the orchestrator: {', '.join(wakes)}. "
