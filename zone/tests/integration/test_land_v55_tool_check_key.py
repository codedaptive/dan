import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[3]
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="zone integration group only",
)

loader = importlib.machinery.SourceFileLoader("cl_tool_key", str(ROOT / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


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


def test_integration_without_landing_falls_back(team):
    top = team.root / cl.INTEGRATION_FOLDER
    assert cl.tool_check_key(team, top, None) == top.name


def test_integration_batch_uses_first_member(team):
    top = team.root / cl.INTEGRATION_FOLDER
    (team.dir / cl.LANDING_FILE).write_text(json.dumps({"batch": [{"change_id": "first"}, {"change_id": "second"}]}))
    assert cl.tool_check_key(team, top, None) == "first"


def test_integration_single_uses_change(team):
    top = team.root / cl.INTEGRATION_FOLDER
    (team.dir / cl.LANDING_FILE).write_text(json.dumps({"change_id": "single"}))
    assert cl.tool_check_key(team, top, None) == "single"


@pytest.mark.parametrize("text", ["bad", "[]"])
def test_invalid_landing_falls_back(team, text):
    top = team.root / cl.INTEGRATION_FOLDER
    (team.dir / cl.LANDING_FILE).write_text(text)
    assert cl.tool_check_key(team, top, None) == top.name

