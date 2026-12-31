"""A by-hand tool-check or join lets the ended pass run a remembered failure again."""
from dan.buildq.read_json import read_json
from dan.landing.shared.commands import now
from dan.model.jin_index_unavailable import JinIndexUnavailable
from dan.ports.landing import LandingPorts


def retry_known_failure(cmd, ports: LandingPorts, team, a):
    """Run cmd, then mark the known_failure that a.wo's request record held before it as retried. No mark when
    Jin's index was unavailable or that known_failure changed while cmd ran."""
    wo = getattr(a, "wo", None)
    rec = read_json(ports.files, team.wo_file(wo)) if wo else None
    if not (isinstance(rec, dict) and rec.get("known_failure")):
        return cmd(ports, team, a)
    try:
        result = cmd(ports, team, a)
    except JinIndexUnavailable:
        raise
    except (Exception, SystemExit):
        _mark_retried(ports, team, wo, rec["known_failure"])
        raise
    _mark_retried(ports, team, wo, rec["known_failure"])
    return result


def _mark_retried(ports: LandingPorts, team, wo: str, failure: dict) -> None:
    rec = read_json(ports.files, team.wo_file(wo))
    if isinstance(rec, dict) and rec.get("known_failure") == failure:
        rec["known_failure"]["retried"] = now(ports)
        team.save_wo(rec)
