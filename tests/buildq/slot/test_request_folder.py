# codechi:test rit
from pathlib import Path

import pytest
from dan.buildq.slot import client as slot


@pytest.mark.parametrize(
    "top, expected",
    [
        ("/x/team-a/wo/buildq/order-1", True),
        (Path("/x/team-a/zwt/buildq"), False),
        ("/x/team-a/jj-integration", False),
        ("/x/team-a/land/itest", False),
        ("/x/other/wo/buildq/order-1", False),
        ("/x/team-a/wo/buildq", False),
        (None, False),
    ],
)
def test_request_folder(top, expected):
    assert slot.request_folder(top) is expected
