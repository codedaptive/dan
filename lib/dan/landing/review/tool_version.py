"""The versions of the tools an ended request's check and join run under."""
from pathlib import Path

from dan.landing.checks.check_key import check_key
from dan.landing.checks.check_rules import check_rules
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts


def tool_version(ports: LandingPorts, team, tree: Path) -> str | None:
    """One string naming ccwuji's version, cctao's version and [land] check_command when set; None when either
    version cannot be read."""
    try:
        wuji = ports.history.wuji.require_version(tree, wait=False)
    except JjError:
        return None
    cctao = check_key(ports, tree, check_rules(ports, team))["cctao_version"]
    if cctao is None:
        return None
    command = team.c("check_command", None)
    return f"ccwuji {'.'.join(map(str, wuji))}, {cctao}" + ("" if command is None else f", check_command {command}")
