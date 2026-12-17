# codechi:test zit
import json
from dan.model.errors import ProcessError
from unittest.mock import Mock

import pytest

from dan.integration.seed_zones import seed_zones


SEED = {"name": "own", "path": "A/own.rs"}
ERROR = {"interface_error": "callers own: incomplete answer, calling zones may be missing"}


def zones(path):
    return {"A/own.rs": "A", "B/caller.rs": "B", "C/caller.rs": "C"}.get(path)


def complete():
    return {"callers": [{"path": "C/caller.rs"}, {"file": "B/caller.rs"}, {"filePath": "A/own.rs"},
                        {"path": "B/caller.rs"}, {"path": "unknown"}],
            "total": 5, "truncated": False,
            "definitions": [{"callers": [{"filePath": "B/caller.rs"}], "total": 1, "truncated": False}]}


@pytest.mark.parametrize("mode, expected", [
    ("complete", (["B", "C"], {})),
    ("truncated", (["B", "C"], ERROR)),
    ("short-definition", (["B", "C"], ERROR)),
    ("null", ([], ERROR)),
    ("timeout", ([], {"interface_error": "callers own: TimeoutExpired"})),
    ("bad-json", ([], {"interface_error": "callers own: JSONDecodeError"})),
    ("not-initialized", ([], {"interface_error": "callers own: JSONDecodeError"})),
    ("missing-binary", ([], {"interface_error": "callers own: FileNotFoundError"})),
], ids=["complete", "truncated", "short-definition", "null", "timeout", "bad-json", "not-initialized", "missing-binary"])
def test_seed_zones(mode, expected):
    data = complete()
    if mode == "truncated":
        data["truncated"], data["total"] = True, 300
    if mode == "short-definition":
        data["definitions"][0]["total"] = 2
    response = {"null": "null", "bad-json": "not json", "not-initialized": ""}.get(mode, json.dumps(data))
    errors = {"timeout": ProcessError("ccting", timeout=60),
              "missing-binary": FileNotFoundError(2, "No such file or directory", "ccting")}
    run = Mock(side_effect=errors[mode]) if mode in errors else Mock(return_value=response)
    try:
        actual = seed_zones("ccting", "/tree", SEED, zones, "A", run=run)
    except OSError:
        actual = None
    assert actual == expected
    if mode == "complete":
        run.assert_called_once_with(["ccting", "callers", "own", "-f", "A/own.rs", "-p", "/tree", "-j", "-l", "10000"])
