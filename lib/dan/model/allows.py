def allows(granted: str, action: str) -> bool:
    if action == "read":
        return granted in ("read", "write")
    return action == "read-write" and granted == "write"
