def land_check_fault(result: dict) -> str | None:
    for key in ("tail", "detail"):
        for line in result.get(key, "").splitlines():
            _, marker, reason = line.partition("Jin cannot run")
            if marker:
                return reason.removeprefix(", for creator").lstrip(": ").strip() or marker
    return None
