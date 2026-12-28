import json
import os
from pathlib import Path
import shutil

import pytest

from dan.adapters.ccwko import Ccwko
from dan.adapters.files import LocalFiles
from dan.adapters.proc import ProcAdapter
from dan.fakes.promotion import FakePolicy
from dan.fakes.promotion_cases import promotion_cases
from dan.paths.local_binary import local_binary


_folder = os.environ.get("CCWKO_FIXTURES")
_fixtures = [json.loads(path.read_text()) for path in sorted(Path(_folder).glob("*.json"))] if _folder else []
_cases = []
for fixture in _fixtures:
    _cases.extend(promotion_cases(fixture) or [pytest.param(
        None, id=fixture["name"],
        marks=pytest.mark.skip(reason=f"{fixture['name']}: no evaluate step; lifecycle steps need an order store"),
    )])


@pytest.fixture(params=["ccwko", "fake"])
def promotion_policy(request):
    if request.param == "fake":
        return FakePolicy(_fixtures)
    binary = local_binary(os.path.expanduser, os.path.exists, "ccwko")
    if os.path.isabs(binary):
        if not (os.path.isfile(binary) and os.access(binary, os.X_OK)):
            pytest.skip("ccwko not installed")
    elif shutil.which(binary) is None:
        pytest.skip("ccwko not installed")
    return Ccwko(ProcAdapter(), LocalFiles(), binary)


@pytest.fixture(params=_cases or [None], ids=lambda case: case["name"] if case else "no-fixtures")
def promotion_case(request):
    if request.param is None:
        pytest.skip("no fixtures")
    if request.param["order"] is not None:
        pytest.skip("needs --order; no store")
    return request.param
