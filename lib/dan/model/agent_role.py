from collections.abc import Mapping


def agent_role(agent: str, table: Mapping[str, Mapping[str, object]]) -> str | None:
    if agent in table:
        return agent
    base, separator, number = agent.rpartition("-")
    if separator and number.isdecimal() and base in table:
        return base
    return None
