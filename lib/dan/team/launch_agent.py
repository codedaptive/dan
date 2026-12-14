"""The agent a session is launched as."""
from collections.abc import Mapping


def launch_agent(cfg: Mapping, kind: str, key: str, agent: str) -> str:
    """`agent` from v1's launch target, or "" for lanes and the orchestrator when the manifest sets agent to an
    empty value (no --agent)."""
    if "agent" in cfg and not cfg["agent"] and (kind == "lane" or key == "orc"):
        return ""          # assistants keep theirs (Kong, Nagatha): their agent is their job
    return agent
