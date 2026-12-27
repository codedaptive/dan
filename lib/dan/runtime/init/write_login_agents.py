from pathlib import Path

from dan.ports.session import RuntimePorts
from dan.runtime.init.login_agents import login_agents


def write_login_agents(ports: RuntimePorts, manifest: Path) -> list[Path]:
    ports.files.ensure_folder(ports.agents)
    paths = []
    for path, data in login_agents(ports, manifest):
        ports.files.write_atomic(path, data)
        paths.append(path)
    return paths
