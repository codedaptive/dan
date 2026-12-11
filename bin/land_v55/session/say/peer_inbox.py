from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def peer_inbox(t, other):
    """The inbox of another team's orchestrator, or of another team's external
    assistant, found among the manifests beside this one."""
    for m in sorted(t.manifest.parent.glob("*.toml")):
        if m == t.manifest:
            continue
        try:
            o = host.Team(m)
        except SystemExit:
            continue
        if o.product == other:
            return o.inbox("orc")
        if other in o.assistants:            # an external assistant, or one with its own home
            return o.inbox(other)
    return None
