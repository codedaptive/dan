from concurrent.futures import Future

from dan.model.team_session import team_session

from ._load_team import _load_team


def _start_terminals(ports, ctx, paths):
    ctx.terminals_started = ports.clock.monotonic()
    for path in paths:
        try:
            _, t2 = _load_team(ports, ctx.cache, path)
            if t2 is None:
                continue
            session = team_session(t2.product)
        except (Exception, SystemExit):
            continue
        if session not in ctx.terminal_jobs:
            ctx.terminal_jobs[session] = _start_session(ports, ctx, session)


def _start_session(ports, ctx, session):
    try:
        terminals = ports.open_terminals(session)
        if terminals is None:
            return None
        return ctx.cache.job(("terminals", session), lambda: ctx.pool.submit(terminals.list))
    except Exception as error:
        failed = Future()
        failed.set_exception(error)
        return failed
