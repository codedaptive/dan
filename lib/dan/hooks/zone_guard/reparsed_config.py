from collections.abc import Iterator
from contextlib import contextmanager

from dan.hooks.zone_guard.unknown_config import unknown_config


@contextmanager
def reparsed_config(ctx, text: str) -> Iterator[None]:
    """While the body judges `text`, argument text a runner hands a shell to parse again, every git command in it
    reads the exports unknown_config gives `text`. Exports the body finds stay; that mark does not."""
    exported, mark = ctx.state.EXPORTED, unknown_config(text)
    ctx.state.EXPORTED = exported | mark
    try:
        yield
    finally:
        exported.update(pair for pair in ctx.state.EXPORTED.items() if pair not in mark.items())
        ctx.state.EXPORTED = exported
