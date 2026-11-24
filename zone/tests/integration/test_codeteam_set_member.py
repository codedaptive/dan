import json

import pytest

from codeteam_set_member import set_member


@pytest.mark.parametrize("case,expected", [
    pytest.param("member", True, id="member"),
    pytest.param("no-record", False, id="no-record"),
    pytest.param("no-set", False, id="record-without-v55-set"),
    pytest.param("other-tree", False, id="record-naming-another-tree"),
    pytest.param("tree-with-nul", False, id="tree-with-nul"),
    pytest.param("not-json", False, id="not-json"),
    pytest.param("no-config", False, id="no-config"),
])
def test_set_member(tmp_path, case, expected):
    root = tmp_path / "ws"
    root.mkdir()
    land = tmp_path / "land"
    land.mkdir()
    config = land / "jj-config.toml"
    config.write_text("")
    record = land / "wo" / "ws.json"
    record.parent.mkdir()
    if case != "no-record":
        data = {"tree": str(tmp_path / "other" if case == "other-tree" else root) + ("\0" if case == "tree-with-nul" else "")}
        if case != "no-set":
            data["v55_set"] = "S"
        record.write_text("not json" if case == "not-json" else json.dumps(data))
    environ = {} if case == "no-config" else {"JJ_CONFIG": str(config)}
    assert set_member(root, environ) is expected
