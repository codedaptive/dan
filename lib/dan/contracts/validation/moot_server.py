from collections.abc import Iterator

import pytest

from .scratch_moot import scratch_moot
from .scratch_moot_record import ScratchMoot


@pytest.fixture(scope="module")
def moot_server(tmp_path_factory: pytest.TempPathFactory) -> Iterator[ScratchMoot]:
    with scratch_moot(tmp_path_factory.mktemp("moot").resolve()) as server:
        yield server
