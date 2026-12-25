"""Resolve a bare team name to its manifest, and send a say or nudge for a team on the other machine to that machine's
forwarder."""
from argparse import Namespace
from pathlib import Path


def resolve_and_route_away(ports, a: Namespace, tool: Path, args: list[str]) -> bool:
    """True when the command was queued for the other machine and main stops here.

    For every command, a bare team name (codegraph) with a teams/<name>.toml becomes that path in `a.manifest`. Then
    for say and nudge, a team that lives on the other machine (~/devlop/.codeteam-hosts.json) has the same command
    queued for that machine's forwarder; see dan.team.mail_route. A say of type REPORT is never
    queued. `tool` is the codeteam checkout main runs from, which holds teams/, share/ and v2/bin/; `args` is main's
    command line, handed on unchanged.
    """
    m = Path(a.manifest)
    if not ports.files.exists(m) and not m.suffix:
        named = tool / "teams" / f"{a.manifest}.toml"
        if ports.files.exists(named):
            a.manifest = str(named)
    if a.cmd not in ("say", "nudge"):
        return False
    if a.cmd == "say" and getattr(a, "type", "").upper() == "REPORT":
        return False
    return ports.route_away(tool, a.manifest, args)
