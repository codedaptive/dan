import importlib.machinery
import importlib.util
from pathlib import Path

import pytest


loader = importlib.machinery.SourceFileLoader(
    "codeteam_slot", str(Path(__file__).resolve().parents[3] / "codeteam-slot")
)
slot = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
loader.exec_module(slot)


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
