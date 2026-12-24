def wuji_holds(parents: dict, tip: str, commit: str) -> bool:
    pending = [tip]
    seen = set()
    while pending:
        current = pending.pop()
        if current == commit:
            return True
        if current not in seen:
            seen.add(current)
            pending.extend(parents.get(current, ()))
    return False
