"""Test reading valid and malformed request records."""
import json
import os
from pathlib import Path

import pytest


@pytest.mark.parametrize("case,expected", [
    pytest.param("good", ("zone/zone", None), id="good"),
    pytest.param("missing", None, id="missing"),
    pytest.param("unreadable", None, id="unreadable"),
    pytest.param("invalid-json", ("not JSON",), id="invalid-json"),
    pytest.param("nested-record", ("not JSON",), id="nested-record"),
    pytest.param("list", ("JSON object",), id="list"),
    pytest.param("no-workspace", ("`workspace`",), id="no-workspace"),
    pytest.param("no-bookmark", ("`bookmark`", "None"), id="no-bookmark"),
    pytest.param("quote-bookmark", ("`bookmark`", repr("zone/'zone")), id="quote-bookmark"),
    pytest.param("dash-bookmark", ("`bookmark`", repr("-zone/zone")), id="dash-bookmark"),
    pytest.param("trailing-dash-bookmark", ("`bookmark`", repr("zone/x-")), id="trailing-dash-bookmark"),
    pytest.param("dotdot-bookmark", ("`bookmark`", repr("zone/x..y")), id="dotdot-bookmark"),
    pytest.param("wrong-tree", ("`tree`",), id="wrong-tree"),
    pytest.param("number-tree", ("`tree`",), id="number-tree"),
    pytest.param("nul-tree", ("`tree`",), id="nul-tree"),
])
def test_read_request_record(tmp_path, load_share, case, expected):
    team = tmp_path / "team"
    folder = team / "wo" / "zone" / "request-one"
    folder.mkdir(parents=True)
    root = Path(os.path.realpath(folder))
    record = team / "land" / "wo" / "request-one.json"
    record.parent.mkdir(parents=True)
    data = {"tree": str(folder), "workspace": "request-one", "bookmark": "zone/zone"}

    if case == "unreadable":
        record.mkdir()  # a directory where the record file should be: read_text raises OSError
    elif case in ("invalid-json", "nested-record", "list"):
        # nested-record: 200000 open brackets make json.loads raise RecursionError, which is answered as not JSON.
        record.write_text({"invalid-json": "{", "nested-record": "[" * 200000, "list": "[]"}[case])
    elif case != "missing":
        if case == "no-workspace":
            del data["workspace"]
        elif case == "no-bookmark":
            del data["bookmark"]
        elif case in ("quote-bookmark", "dash-bookmark", "trailing-dash-bookmark", "dotdot-bookmark"):
            data["bookmark"] = {
                "quote-bookmark": "zone/'zone", "dash-bookmark": "-zone/zone",
                "trailing-dash-bookmark": "zone/x-", "dotdot-bookmark": "zone/x..y",
            }[case]
        elif case in ("wrong-tree", "number-tree", "nul-tree"):
            # number-tree is not a string; nul-tree makes realpath raise ValueError. Both are answered as not this folder.
            data["tree"] = {"wrong-tree": str(team / "elsewhere"), "number-tree": 42,
                            "nul-tree": str(folder) + "\x00"}[case]
            expected += (repr(data["tree"]),)
        record.write_text(json.dumps(data))

    result = load_share("claude-hooks/read_request_record.py").read_request_record(record, root)
    if case in ("missing", "unreadable"):
        # the problem text carries the OS error string, which differs by platform: check its start only
        bookmark, problem = result
        assert bookmark is None
        assert isinstance(problem, str) and problem.startswith("it cannot be read (")
    elif case == "good":
        assert result == expected
    else:
        bookmark, problem = result
        assert bookmark is None
        assert isinstance(problem, str)
        assert all(token in problem for token in expected)
