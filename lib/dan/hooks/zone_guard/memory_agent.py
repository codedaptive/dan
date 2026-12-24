from dan.hooks.session import Session


def memory_agent(ctx: Session) -> str | None:
    return (ctx.state.AGENT_TYPE or "") if ctx.state.AGENT_ID else None
