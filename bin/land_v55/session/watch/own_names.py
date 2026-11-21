from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def own_names(t, name):
    if name == "orc":
        return {t.orc_name(), "orc"}
    return {name, host.coord_name(name)}
