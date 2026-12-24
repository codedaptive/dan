from collections.abc import Iterator

import pytest

from .moot_server import moot_server  # noqa: F401
from .scratch_moot_record import ScratchMoot


@pytest.fixture(scope="module")
def moot_url(moot_server: ScratchMoot) -> Iterator[str]:
    yield moot_server.url
