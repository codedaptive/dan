"""The guard's ledger, whose changelog lines the docs stamp uses."""
from pathlib import Path

from dan.ports.landing import LandingPorts

from .records import guard_name


def guard_ledger(team, *, ports: LandingPorts) -> str | None:
    guard = guard_name(team)
    return team.c("guard_ledger", None) or next(
        (str(d) for d in (team.root / "exchange" / guard / "ledger", team.root / "design" / guard / "ledger") if ports.files.exists(d)), None)


def ledger_entry(ports: LandingPorts, ledger: str | None, wo: str) -> Path | None:
    if not ledger:
        return None
    path = Path(ports.files.expanduser(ledger), "changelog", f"{wo}.md")
    return path if ports.files.exists(path) else None
