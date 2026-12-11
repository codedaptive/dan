host: object  # bin/watch-agent's globals (set by it before this file runs) or bin/codeteam's namespace (set by bind in land_v55/session/__init__.py): read at call time


def records_of(path):
    """Every JSON record of a transcript, in order; [] when there is no transcript. A line that does not parse is
    skipped: the last line may be half written."""
    if not path.exists():
        return []
    records = []
    for line in path.read_text(errors="replace").splitlines():
        try:
            records.append(host.json.loads(line))
        except ValueError:
            continue
    return [record for record in records if isinstance(record, dict)]
