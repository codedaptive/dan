from dan.landing.shared.commands import REFUSED, die
from dan.ports.landing import LandingPorts


def g7_refused_hold(ports: LandingPorts, what: str, rec: dict, uses_jin: bool) -> None:
    if not uses_jin and rec.get("g7_refused"):
        details = "; ".join(f"{r['step']}: {r['reason']}" for r in rec["g7_refused"])
        die(ports, f"{what}: {details}; landing held until the refusal is fixed and g7-run runs again", REFUSED)
