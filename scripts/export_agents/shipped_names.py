"""shipped_names: the agent -> shipped job name table from mapping.toml, seats first, in the mapping's order."""


def shipped_names(mapping: dict) -> dict[str, str]:
    """Returns each shipped role (a seat with an agent, then each subagent) mapped to its shipped name. A seat whose
    agent is empty (the publisher) ships no agent file and is left out."""
    names = {seat["agent"]: seat["name"] for seat in mapping["seats"].values() if seat["agent"]}
    names.update(mapping["subagents"])
    return names
