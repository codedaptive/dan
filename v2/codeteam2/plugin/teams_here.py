from .configured_teams import configured_teams
from .herdr_session_name import herdr_session_name
from .manifest_info import manifest_info


def teams_here():
    """The configured teams that use the herdr session this command runs in."""
    here = herdr_session_name()
    out = []
    for mf, auto in configured_teams():
        try:
            product, session = manifest_info(mf)
        except (OSError, ValueError):
            continue
        if session == here:
            out.append((mf, product, auto))
    return out
