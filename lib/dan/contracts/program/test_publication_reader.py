# codechi:test zut
import pytest

from dan.fakes.publication_reader import FakePublicationReader


@pytest.fixture
def publication_reader():
    return FakePublicationReader({
        ("shared", "alpha"): ("push-pending", None, None),
        ("shared", "beta"): ("published", None, None),
        ("loop", "alpha"): ("failed", "zone-test", "test failed"),
    })
