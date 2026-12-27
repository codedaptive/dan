from collections.abc import Iterator
from contextlib import contextmanager

from dan.hooks.session import Session


@contextmanager
def commands_ahead(ctx: Session, ahead: bool) -> Iterator[None]:
    entry = ctx.state.AHEAD
    ctx.state.AHEAD = entry or ahead
    try:
        yield
    finally:
        ctx.state.AHEAD = entry
