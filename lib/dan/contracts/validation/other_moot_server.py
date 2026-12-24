from collections.abc import Iterator
from uuid import UUID

import pytest

from .moot_server import moot_server  # noqa: F401
from .scratch_moot import scratch_moot
from .scratch_moot_record import ScratchMoot


@pytest.fixture(scope="module")
def other_moot_server(
    tmp_path_factory: pytest.TempPathFactory, moot_server: ScratchMoot,
) -> Iterator[ScratchMoot]:
    with scratch_moot(tmp_path_factory.mktemp("other-moot").resolve()) as server:
        if UUID(server.estate_id) == UUID(moot_server.estate_id):
            pytest.fail(f"Scratch servers share estate_id {server.estate_id}")
        yield server
