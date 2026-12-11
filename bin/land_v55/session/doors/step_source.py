from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def step_source(t, step):
    return {"integrate": t.exchange, "promote": t.integration}[step]
