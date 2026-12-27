import plistlib
from pathlib import Path

from dan.model.launchd_job import launchd_job
from dan.ports.session import RuntimePorts
from dan.runtime.init.agent_label import agent_label


def login_agents(ports: RuntimePorts, manifest: Path) -> list[tuple[Path, bytes]]:
    command = [ports.python, str(ports.checkout / "v2" / "bin" / "codeteam2")]
    agents = []
    for name, arguments, schedule in (
        ("login", ["up", str(manifest), "--resume", "--if-was-up"], {"RunAtLoad": True}),
        ("minute", ["ensure-loop", str(manifest)], {"StartInterval": 60}),
    ):
        path = ports.agents / f"{agent_label(manifest, name)}.plist"
        agents.append((path, plistlib.dumps(launchd_job(path.stem, command + arguments, ports.home, keys=schedule))))
    return agents
