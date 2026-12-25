"""_start_terminals: the list of live terminals, started in the refresh's pool."""


def _start_terminals(ports, ctx):
    """The job listing every live terminal (one still in flight from an earlier refresh is reused), or None when this
    environment names no terminal server."""
    terminals = ports.open_terminals(ports.environ)
    if terminals is None:
        return None
    return ctx.cache.job(("terminals", "list"), lambda: ctx.pool.submit(terminals.list))
