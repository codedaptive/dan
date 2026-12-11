"""Resolve a bare team name to its manifest, and send a say or nudge for a team on the other machine to that machine's
forwarder."""
import importlib.util
from argparse import Namespace
from pathlib import Path


def resolve_and_route_away(a: Namespace, tool: Path, args: list[str]) -> bool:
    """True when the command was queued for the other machine and main stops here.

    For every command, a bare team name (codegraph) with a teams/<name>.toml becomes that path in `a.manifest`. Then
    for say and nudge, a team that lives on the other machine (~/devlop/.codeteam-hosts.json) has the same command
    queued for that machine's forwarder; see share/codeteam_mail_route.py. `tool` is the codeteam checkout main runs
    from, which holds teams/, share/ and v2/bin/; `args` is main's command line, handed on unchanged.
    """
    m = Path(a.manifest)
    if not m.exists() and not m.suffix:
        named = tool / "teams" / f"{a.manifest}.toml"
        if named.exists():
            a.manifest = str(named)
    if a.cmd not in ("say", "nudge"):
        return False
    spec = importlib.util.spec_from_file_location("codeteam_mail_route", tool / "share" / "codeteam_mail_route.py")
    route = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(route)
    return route.route_away(a.manifest, str(tool / "v2" / "bin" / "codeteam2"), args)
