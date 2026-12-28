from collections.abc import Callable, Container, Iterator
from contextlib import contextmanager
from functools import partial

from dan.hooks.zone_guard.session_guarded import session_guarded


@contextmanager
def shadow_exports(state, prefix: dict[str, str], session: Container[str]) -> Iterator[Callable[[], None]]:
    names = state.EXPORTED.keys() | session_guarded(session)
    shadowed = {k: v for k, v in prefix.items() if k in names}
    unknown = {name: "$" + name for name in shadowed}
    state.EXPORTED = state.EXPORTED | unknown
    state._depth += 1
    try:
        yield partial(state.EXPORTED.update, shadowed)
    finally:
        state._depth -= 1
        state.EXPORTED.update(unknown)
