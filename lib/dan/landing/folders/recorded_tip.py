def recorded_tip(recorded: list[dict], word: str) -> str | None:
    zone, slash, wo = word.partition("/")
    for entry in recorded:
        request = entry.get("request")
        if entry.get("zone") == zone and (not slash or not request or request.removeprefix("rwt-") == wo):
            return entry.get("tip")
    return None
