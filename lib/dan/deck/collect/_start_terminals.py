def _start_terminals(ports, ctx, session):
    terminals = ports.open_terminals(session)
    if terminals is None:
        return None
    return ctx.cache.job(("terminals", session), lambda: ctx.pool.submit(terminals.list))
