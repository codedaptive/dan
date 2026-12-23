from dan.hooks.session import Session


def seat_key(ctx: Session) -> str:
    key = ctx.env.get("CODETEAM_SESSION")
    try:
        session = ctx.ports.team.session(key) if key else None
    except (Exception, SystemExit):
        return ctx.LANE
    return session.key if session is not None else ctx.LANE
