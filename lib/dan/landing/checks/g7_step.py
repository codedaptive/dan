from dan.landing.shared.commands import die
from dan.ports.landing import LandingPorts


def g7_step(ports: LandingPorts, rec: dict, name: str) -> tuple[str, str]:
    commands = {s["step"]: s["command"] for s in rec.get("g7", [])}
    if name not in commands:
        die(ports, f"g7-run --step {name}: no such step; the landing's steps: {', '.join(commands)}")
    return name, commands[name]
