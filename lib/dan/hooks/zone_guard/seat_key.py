from dan.hooks.session import Session
from dan.model.session_key import session_key


def seat_key(ctx: Session) -> str:
    key = session_key(ctx.env)
    try:
        session = ctx.ports.team.session(key) if key else None
    except (Exception, SystemExit):
        return ctx.LANE
    return session.key if session is not None else ctx.LANE
