from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def drop(box: Path, msg: dict):
    """One message, one file; written aside and renamed in, so a reader never
    sees half a message."""
    box.mkdir(parents=True, exist_ok=True)
    name = f"{host.time.time_ns()}-{host.os.getpid()}-{msg['from']}".replace("/", "_").replace(" ", "_")
    tmp = box / f"{name}.tmp"
    tmp.write_text(host.json.dumps(msg))
    tmp.rename(box / f"{name}.json")
