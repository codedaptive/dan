from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def ready_names(t, step, features, tip):
    want = host.ready_text(step, features, tip)
    have = set()
    for line in (t.general.read_text().splitlines() if t.general.exists() else []):
        parts = [x.strip() for x in line.split("|")]
        if len(parts) >= 4 and parts[2].startswith("READY") and parts[3] == want:
            have.add(parts[1])
    return have
