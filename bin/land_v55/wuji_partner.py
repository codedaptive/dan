from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def wuji_partner(word: str) -> str:
    """The name ccwuji's --with takes for one of land's partner words (request_partners): Wuji knows a request by its
    workspace name, rwt-<wo>, so ZONE/REQUEST becomes ZONE/rwt-REQUEST; a ZONE word is unchanged."""
    zone, slash, wo = word.partition("/")
    return f"{zone}/rwt-{wo}" if slash else word
