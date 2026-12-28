from dan.landing.documents.request_squashes import request_squashes
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def clear_request_squashes(ports: LandingPorts, team: LandingTeam, accepted: str) -> None:
    from dan.landing.approval.storage import mark_approval_published

    try:
        requests = request_squashes(ports, team)
    except Exception as error:
        ports.emit(f"accept-positions: could not list request squashes: {error!r}", file=ports.stderr())
        return
    for key, zone, commit in requests:
        if commit != accepted:
            continue
        ref = f"refs/wuji/request-squash/{zone}/rwt-{key.removeprefix('docs:')}"
        try:
            mark_approval_published(ports, team, key, commit)
            ports.git_history.update_ref(
                str(team.repo), ref, None, expected=commit, reason=f"{key} published (accept-positions)"
            )
        except Exception as error:
            ports.emit(f"accept-positions: could not clear {ref}: {error!r}", file=ports.stderr())
