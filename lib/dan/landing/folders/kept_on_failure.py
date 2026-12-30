from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager

from dan.model.errors import JjError
from dan.ports.landing import LandingPorts


@contextmanager
def kept_on_failure(ports: LandingPorts, line: Callable[[str], str]) -> Iterator[None]:
    """Print why one folder's removal stopped, and let the others go on."""
    try:
        yield
    except (JjError, OSError) as error:
        ports.emit(line(str(error)), file=ports.stderr())
    except SystemExit as error:
        if error.code == 3 and getattr(error, "rule", None) in (
                "proof-unavailable", "proof-mismatch", "attribution-missing", "already-joined"):
            raise
        ports.emit(line("not removed"), file=ports.stderr())
