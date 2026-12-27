import plistlib
from pathlib import Path

from dan.model.jobs import PREFIX
from dan.ports.session import RuntimePorts


def login_agents(ports: RuntimePorts, manifest: Path) -> list[tuple[Path, bytes]]:
    command = [ports.python, str(ports.checkout / "v2" / "bin" / "codeteam2")]
    agents = []
    for name, arguments, schedule in (
        ("login", ["up", str(manifest), "--resume", "--if-was-up"], {"RunAtLoad": True}),
        ("minute", ["ensure-loop", str(manifest)], {"StartInterval": 60}),
    ):
        path = ports.agents / f"{PREFIX}.dan.{manifest.stem}.{name}.plist"
        agents.append((path, plistlib.dumps({
            "Label": path.stem,
            "ProgramArguments": command + arguments,
            "EnvironmentVariables": {
                "PATH": f"/opt/homebrew/bin:{ports.agents.parent.parent}/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
            },
            "ProcessType": "Interactive",
            **schedule,
        })))
    return agents
