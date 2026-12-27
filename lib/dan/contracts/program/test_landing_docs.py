"""Supply implementations of the landing documentation port."""

import pytest

from dan.fakes.landing_docs import MemoryLandingDocs


@pytest.fixture(params=["memory"])
def landing_docs(request):
    return MemoryLandingDocs()
