host: object  # bin/watch-agent's globals (set by it before this file runs) or bin/codeteam's namespace (set by bind in land_v55/session/__init__.py): read at call time


def herdr_of(herdr_session: str):
    """The loop's herdr client for one herdr session (a team manifest's [v2] herdr_session)."""
    return host.loop_module("herdr").Herdr(herdr_session)
