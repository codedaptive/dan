import importlib
import json
import os
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="zone integration group only",
)

cl = setup.load_entry("cl_tool_key")


@pytest.fixture
def team(tmp_path):
    directory = tmp_path / "land"
    (directory / "wo").mkdir(parents=True)
    return SimpleNamespace(dir=directory, root=tmp_path / "team")


def save(team, name, data):
    (team.dir / "wo" / name).write_text(json.dumps(data))


def test_explicit_key_wins(team, tmp_path):
    save(team, "a.json", {"tree": str(tmp_path), "wo": "other"})
    assert cl.tool_check_key(team, tmp_path, "chosen") == "chosen"


def test_empty_key_uses_first_matching_valid_record(team, tmp_path):
    (team.dir / "wo" / "00.json").write_text("{")
    save(team, "01.json", {"tree": str(tmp_path)})
    save(team, "02.json", {"wo": "missing-tree"})
    save(team, "03.json", {"tree": str(tmp_path / "else"), "wo": "mismatch"})
    save(team, "04.json", {"tree": str(tmp_path / "."), "wo": "first"})
    save(team, "05.json", {"tree": str(tmp_path), "wo": "second"})
    assert cl.tool_check_key(team, tmp_path, "") == "first"


def test_mismatching_tree_falls_back_to_folder_name(team, tmp_path):
    save(team, "a.json", {"tree": str(tmp_path / "else"), "wo": "wrong"})
    top = tmp_path / "checkout"
    assert cl.tool_check_key(team, top, None) == "checkout"


@pytest.mark.parametrize("text, expected", [
    (None, None),
    (json.dumps({"batch": [{"change_id": "first"}, {"change_id": "second"}]}), "first"),
    (json.dumps({"change_id": "single"}), "single"),
    ("bad", None),
    ("[]", None),
], ids=["no-landing", "batch", "single", "invalid-json", "invalid-shape"])
def test_integration_landing_key(team, text, expected):
    top = team.root / cl.INTEGRATION_FOLDER
    if text is not None:
        (team.dir / cl.LANDING_FILE).write_text(text)
    assert cl.tool_check_key(team, top, None) == (top.name if expected is None else expected)

