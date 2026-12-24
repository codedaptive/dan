"""A by-hand tool-check or join lets the ended pass run a remembered failure again."""
from dan.buildq.read_json import read_json
from dan.landing.shared.commands import now
from dan.ports.landing import LandingPorts


def retry_known_failure(cmd, ports: LandingPorts, team, a):
    """Mark the known_failure of a.wo's request record as retried, when it has one, then run cmd."""
    wo = getattr(a, "wo", None)
    rec = read_json(ports.files, team.wo_file(wo)) if wo else None
    if isinstance(rec, dict) and rec.get("known_failure"):
        rec["known_failure"]["retried"] = now(ports)
        team.save_wo(rec)
    return cmd(ports, team, a)
