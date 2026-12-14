"""_start_herdr: a herdr session's pane and agent lists, started in the refresh's pool."""


def _start_herdr(ports, ctx, session):
    """Start this herdr session's pane list and agent list in the pool (once per refresh); returns its key in
    ctx.views. A herdr object passed in serves every session."""
    key = None if ctx.herdr else session
    if key not in ctx.views:
        client = ctx.herdr or ports.open_panes(session)
        ctx.views[key] = [
            ctx.cache.job(("herdr", session, "pane"), lambda: ctx.pool.submit(client.panes)),
            ctx.cache.job(("herdr", session, "agent"), lambda: ctx.pool.submit(client.agents)),
        ]
    return key
