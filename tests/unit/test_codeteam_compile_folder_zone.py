# codechi:test zut
from unittest.mock import Mock, call

import pytest

from dan.review.attribution import compile_folder_zone


@pytest.mark.parametrize("name, owners, expected, calls", [
    pytest.param("compile alpha (share/x)", {"share/x": "beta"}, "beta", [call("share/x")],
                 id="folder_owner_differs"),
    pytest.param("compile alpha (share/x)", {"share/x": "orc"}, "orc", [call("share/x")],
                 id="folder_owner_orc"),
    pytest.param("tests alpha", {}, None, [], id="non_compile"),
    pytest.param("compile batch (cause)", {}, "orc", [], id="batch"),
    pytest.param("compile alpha (share/x", {}, None, [], id="missing_closing_parenthesis"),
])
def test_compile_folder_zone(name, owners, expected, calls):
    folder_owner = Mock(side_effect=owners.__getitem__)
    assert compile_folder_zone(name, folder_owner) == expected
    assert folder_owner.call_args_list == calls
