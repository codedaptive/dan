from pathlib import Path

from dan.model.agent_label import agent_label


def minute_agent_loaded(ports, manifest: Path) -> bool:
    return ports.launchd.job_status(agent_label(manifest, "minute")) is not None
