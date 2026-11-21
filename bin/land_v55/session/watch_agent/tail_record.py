host: object  # set by bin/watch-agent before this file runs: its globals, read at call time


def tail_record(path):
    """Last parseable JSON record, reading only the end of the file."""
    try:
        size = path.stat().st_size
        with path.open("rb") as fh:
            fh.seek(max(0, size - 65536))
            lines = fh.read().decode("utf-8", "ignore").splitlines()
        for line in reversed(lines):
            line = line.strip()
            if line.startswith("{"):
                try:
                    return host.json.loads(line)
                except Exception:
                    continue
    except Exception:
        pass
    return None
