from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def api_error_stall(transcript, tail_bytes=262144):
    """(error, epoch) when the transcript's last user/assistant entry is an API error, else None."""
    try:
        with open(transcript, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - tail_bytes))
            lines = f.read().decode("utf-8", "ignore").splitlines()
    except OSError:
        return None
    for line in reversed(lines):
        if '"type":"user"' not in line and '"type":"assistant"' not in line \
                and '"type": "user"' not in line and '"type": "assistant"' not in line:
            continue
        try:
            d = host.json.loads(line)
        except ValueError:
            continue
        if d.get("type") not in ("user", "assistant"):
            continue
        if d.get("type") == "assistant" and d.get("isApiErrorMessage"):
            ts = d.get("timestamp", "")
            try:
                when = host.datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
            except ValueError:
                when = host.time.time()
            return (d.get("error") or "api error", when)
        return None
    return None
