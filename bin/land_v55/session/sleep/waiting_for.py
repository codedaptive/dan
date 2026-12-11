from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def waiting_for(t, n):
    """Messages in n's inbox addressed to n by name: work it has not seen."""
    box, mine, found = t.inbox(n), host.own_names(t, n), []
    for f in sorted(box.glob("*.json")) if box.exists() else []:
        try:
            m = host.json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if mine & {x.strip() for x in m.get("to", "").split(",")}:
            found.append(m)
    return found
