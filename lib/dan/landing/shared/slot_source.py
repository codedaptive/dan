from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

SLOT_SOURCE: ContextVar[str | None] = ContextVar("SLOT_SOURCE", default=None)


@contextmanager
def slot_source(source: str) -> Iterator[None]:
    token = SLOT_SOURCE.set(source)
    try:
        yield
    finally:
        SLOT_SOURCE.reset(token)
