# waiting_rows: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def waiting_rows(rows: list[tuple[str, dict]], name: str) -> list[tuple[str, dict]]:
    """The queue_rows rows whose entry waits on name's review (any case), oldest request first. sorted is stable, so
    entries asked at the same time keep their take order."""
    name = name.casefold()
    return sorted((row for row in rows if name in (n.casefold() for n in row[1]["names"])),
                  key=lambda row: dt.datetime.fromisoformat(row[1]["asked"]))
