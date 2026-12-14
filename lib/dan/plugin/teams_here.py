from .configured_teams import configured_teams
from .herdr_session_name import herdr_session_name
from .manifest_info import manifest_info


def teams_here(ports):
    """The configured teams that use the herdr session this command runs in."""
    here = herdr_session_name(ports)
    out = []
    for mf, auto in configured_teams(ports):
        try:
            product, session = manifest_info(ports, mf)
        except (OSError, ValueError):
            continue
        if session == here:
            out.append((mf, product, auto))
    return out
