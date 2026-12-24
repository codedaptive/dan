from dan.hooks.session import Session
from dan.ports.team_session_key import team_session_key


def seat_key(ctx: Session) -> str:
    try:
        session = team_session_key(ctx.ports.team, ctx.env)
    except (Exception, SystemExit):
        return ctx.LANE
    return session.key if session is not None else ctx.LANE
