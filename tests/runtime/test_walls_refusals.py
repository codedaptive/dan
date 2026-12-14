import importlib.machinery
import importlib.util
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def codeteam(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setenv("SSH_AUTH_SOCK", "")
    monkeypatch.setenv("PATH", "")
    monkeypatch.setenv("GIT_SSH_COMMAND", "")
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    loader = importlib.machinery.SourceFileLoader("codeteam_walls_test", str(ROOT / "bin" / "codeteam"))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    # Limit both packages to the temporary checkout for this test.
    import dan.program
    import dan.paths
    for package in (dan.program, dan.paths):
        monkeypatch.setattr(package, "__path__", [str(tmp_path / "lib/dan" / package.__name__.split(".")[-1])])
        monkeypatch.delitem(sys.modules, package.__name__ + ".walls", raising=False)
        monkeypatch.delattr(package, "walls", raising=False)
    monkeypatch.setattr(module, "TOOL_DIR", tmp_path)
    yield module
    for package in (dan.program, dan.paths):
        sys.modules.pop(package.__name__ + ".walls", None)
        if hasattr(package, "walls"):
            del package.walls


def _write_fake(folder, source):
    folder.mkdir(parents=True, exist_ok=True)
    if folder.name == "share":
        for package in ("program", "paths"):
            module = folder.parent / "lib/dan" / package / "walls.py"
            module.parent.mkdir(parents=True)
            module.write_text(source)
    else:
        (folder / "lane_walls.py").write_text(source)


def test_hooks_only_module_is_not_used(codeteam, tmp_path):
    _write_fake(tmp_path / "share" / "claude-hooks", """
def load_walls(**kwargs):
    return None

def refused_by(path, walls):
    return 'hooks-owner'
""")
    with pytest.raises(SystemExit) as error:
        codeteam.walls_refusals(tmp_path / "team.json", {"cli": {"path": "x"}}, "cli", ["x/a"])
    message = str(error.value)
    assert "lane_walls unavailable" in message
    assert str(tmp_path / "share") in message
    assert str(tmp_path / "share" / "claude-hooks") not in message
    assert "nothing was pushed" in message


def test_missing_module_reports_only_share(codeteam, tmp_path):
    with pytest.raises(SystemExit) as error:
        codeteam.walls_refusals(tmp_path / "team.json", {"cli": {"path": "x"}}, "cli", ["x/a"])
    message = str(error.value)
    assert "lane_walls unavailable" in message
    assert str(tmp_path / "share") in message
    assert str(tmp_path / "share" / "claude-hooks") not in message
    assert "nothing was pushed" in message


def test_share_module_verdicts_and_wall_arguments(codeteam, tmp_path):
    _write_fake(tmp_path / "share", """
arguments = None

def load_walls(**kwargs):
    global arguments
    arguments = kwargs
    return 'loaded-walls'

def refused_by(path, walls):
    if walls != 'loaded-walls':
        return 'wrong-walls'
    return {'x/a': 'share-owner', 'x/b': 'other-owner'}.get(path)
""")
    _write_fake(tmp_path / "share" / "claude-hooks", """
def load_walls(**kwargs):
    return None

def refused_by(path, walls):
    return 'hooks-owner'
""")
    team_file = tmp_path / "team.json"
    manifest = tmp_path / "team.toml"
    lanes = {"cli": {"path": "x", "owns": ["x/**", "bin/tool"]}}
    assert codeteam.walls_refusals(team_file, lanes, "cli", ["x/b", "x/ok", "x/a"], manifest=manifest) == [
        ("x/b", "other-owner"), ("x/a", "share-owner")
    ]
    assert sys.modules["dan.program.walls"].arguments == {
        "lane": "cli", "zone": "x", "owns": ["x/**", "bin/tool"],
        "team_json": team_file, "codeteam_home": tmp_path, "manifest": manifest,
    }
    assert str(tmp_path / "lib/dan/program") in sys.modules["dan.program"].__path__
    assert str(tmp_path / "share" / "claude-hooks") not in sys.path
