from __future__ import annotations

import inspect

host: object


def join_base(base: str | None) -> dict:
    """The base= keyword for codeteam_jj.join when it takes one (shared's no-own-commits check) and base is known;
    else no keyword, so the join behaves as before shared's change."""
    if not base:
        return {}
    try:
        takes = "base" in inspect.signature(host.codeteam_jj.join).parameters
    except (TypeError, ValueError):
        return {}
    return {"base": base} if takes else {}
