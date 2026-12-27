from pathlib import Path

from dan.runtime.init.agent_label import agent_label


def minute_agent_loaded(ports, manifest: Path) -> bool:
    return ports.launchd.job_status(agent_label(manifest, "minute")) is not None
