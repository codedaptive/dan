# codechi:test zut
from contextlib import nullcontext

import pytest

from assert_make_with_lead import assert_make_with_lead


@pytest.mark.parametrize("line,expectation", [
    pytest.param("test-writers may run make zone-test-one through the lead's test-runner", pytest.raises(AssertionError), id="modal"),
    pytest.param("the lead's test-runner runs make zone-test-one", nullcontext(), id="lead"),
    pytest.param("coders started make zone-test-one through the lead's test-runner", pytest.raises(AssertionError), id="started"),
    pytest.param("test-writers running make zone-test-one through the lead's test-runner", pytest.raises(AssertionError), id="running"),
    pytest.param("coders run make zone-test-one through the lead's test-runner", pytest.raises(AssertionError), id="run"),
    pytest.param("coder start make zone-test-one through the lead's test-runner", pytest.raises(AssertionError), id="start"),
    pytest.param("coders can run make zone-test-one through the lead's test-runner", pytest.raises(AssertionError), id="can"),
    pytest.param("writers also run make zone-test-one through the lead's test-runner", pytest.raises(AssertionError), id="also"),
    pytest.param("coders will run make zone-test-one through the lead's test-runner", pytest.raises(AssertionError), id="will"),
])
def test_make_with_lead_guard(line, expectation):
    walls = "every agent you start on the lead's granted turn normally through its test-runner never run tests or checks of their own"
    with expectation:
        assert_make_with_lead([walls, line])
