import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_seed_zones import seed_zones


SEED = {"name": "own", "path": "A/own.rs"}
ERROR = {"interface_error": "codegraph callers own: incomplete answer, calling zones may be missing"}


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
    ("timeout", ([], {"interface_error": "codegraph callers own: TimeoutExpired"})),
    ("bad-json", ([], {"interface_error": "codegraph callers own: JSONDecodeError"})),
], ids=["complete", "truncated", "short-definition", "null", "timeout", "bad-json"])
def test_seed_zones(mode, expected):
    data = complete()
    if mode == "truncated":
        data["truncated"], data["total"] = True, 300
    if mode == "short-definition":
        data["definitions"][0]["total"] = 2
    response = {"null": "null", "bad-json": "not json"}.get(mode, json.dumps(data))
    run = Mock(side_effect=subprocess.TimeoutExpired("cg", 60)) if mode == "timeout" else Mock(return_value=response)
    assert seed_zones("cg", "/tree", SEED, zones, "A", run=run) == expected
    if mode == "complete":
        run.assert_called_once_with(["cg", "callers", "own", "-f", "A/own.rs", "-p", "/tree", "-j", "-l", "10000"])
