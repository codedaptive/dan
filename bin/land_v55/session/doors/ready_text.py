from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


# ---- moving up: READY from every decider, for the exact set and source tip
def ready_text(step, features, tip):
    return f"{step} {','.join(sorted(features))} @{tip[:10]}"
