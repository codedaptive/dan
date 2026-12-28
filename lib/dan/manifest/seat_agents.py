from collections.abc import Mapping


def seat_agents(manifest: Mapping) -> dict[str, str | None]:
    agents = {assistant["name"]: assistant.get("agent") for assistant in manifest.get("assistants", [])}
    for lane in manifest.get("lanes", []):
        agents[lane["name"]] = lane.get("agent", manifest.get("lane_agent"))
    agents["orc"] = manifest.get("orc_agent")
    return agents
