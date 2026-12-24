from dan.model.process import Result


def config_entries(found: Result) -> list[tuple[str, str | None]]:
    entries = []
    for entry in filter(None, found.text().split("\0")):
        key, eq, value = entry.partition("\n")
        entries.append((key, value if eq else None))
    return entries
