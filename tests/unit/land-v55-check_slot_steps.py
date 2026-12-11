from types import SimpleNamespace
from unittest.mock import Mock

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_check_slot")


def make_team(tmp_path, check=None, command="", zones=None):
    return SimpleNamespace(root=tmp_path, m={"env": {"ZONE_CHECK_CMD": command}}, zones=zones or {"app": ["app"]},
                           integration="integration", c=lambda key, default=None: {"check": check, "gates": "gate {integration}"}.get(key, default))


def test_probe_and_expand_manifest_command(monkeypatch, tmp_path):
    team = make_team(tmp_path, "ignored", "{root}/run {home}/tool")
    run = Mock(return_value=SimpleNamespace(returncode=2, stderr="No rule to make target 'check'"))
    monkeypatch.setattr(cl, "run", run)
    result = cl.check_slot_steps(team, tmp_path / "tree", ["app"])
    assert result == [("compile app (app)", f"ZONE_CHECK=1 ZONE_CHECK_CMD='{tmp_path}/run {tmp_path}/team/tool' {cl.HERE}/zone-tool check app")]
    run.assert_called_once_with(tmp_path / "tree", "make", "-n", "--no-print-directory", "check", check=False)


@pytest.mark.parametrize("returncode, stderr, enabled", [
    pytest.param(2, "No rule to make target 'check'", False, id="missing-target"),
    pytest.param(0, "", True, id="make-target"),
])
def test_check_slot_from_make_target(monkeypatch, tmp_path, returncode, stderr, enabled):
    monkeypatch.setattr(cl, "run", Mock(return_value=SimpleNamespace(returncode=returncode, stderr=stderr)))
    result = cl.check_slot_steps(make_team(tmp_path), tmp_path, ["app"])
    if enabled:
        assert result == [("compile app (app)", f"ZONE_CHECK=1 ZONE_CHECK_CMD='' {cl.HERE}/zone-tool check app")]
    else:
        assert result is None


def test_compile_steps_checks_each_folder_before_gates(monkeypatch, tmp_path):
    team = make_team(tmp_path, command="make check", zones={"a": ["a"], "b": ["b"]})
    monkeypatch.setattr(cl, "run", Mock(return_value=SimpleNamespace(returncode=0, stderr="")))
    assert cl.compile_steps(team, tmp_path, ["a", "b"]) == [
        ("compile a (a)", f"ZONE_CHECK=1 ZONE_CHECK_CMD='make check' {cl.HERE}/zone-tool check a"),
        ("compile b (b)", f"ZONE_CHECK=1 ZONE_CHECK_CMD='make check' {cl.HERE}/zone-tool check b"),
        ("repo gates", "gate integration"),
    ]


def test_compile_empty_check_skips_slot_and_default(monkeypatch, tmp_path):
    slot = Mock(return_value=[("bad", "bad")])
    default = Mock(return_value="bad")
    monkeypatch.setattr(cl, "check_slot_steps", slot, raising=False)
    monkeypatch.setattr(cl, "default_check", default)
    assert cl.compile_steps(make_team(tmp_path, ""), tmp_path, ["app"]) == [("repo gates", "gate integration")]
    slot.assert_not_called()
    default.assert_not_called()


def test_compile_uses_slot_before_gates(monkeypatch, tmp_path):
    slot = Mock(return_value=[("compile app", "slot")])
    monkeypatch.setattr(cl, "check_slot_steps", slot, raising=False)
    monkeypatch.setattr(cl, "run", Mock(return_value=SimpleNamespace(returncode=2, stderr="No rule to make target 'check'")))
    assert cl.compile_steps(make_team(tmp_path, "explicit"), tmp_path, ["app"]) == [("compile app", "slot"), ("repo gates", "gate integration")]


@pytest.mark.parametrize("check,expected", [(None, "default"), ("explicit", "explicit")])
def test_compile_no_slot_uses_default_or_explicit(monkeypatch, tmp_path, check, expected):
    monkeypatch.setattr(cl, "check_slot_steps", Mock(return_value=None), raising=False)
    monkeypatch.setattr(cl, "run", Mock(return_value=SimpleNamespace(returncode=2, stderr="No rule to make target 'check'")))
    monkeypatch.setattr(cl, "default_check", Mock(return_value="default"))
    assert cl.compile_steps(make_team(tmp_path, check), tmp_path, ["app"]) == [("type check", expected), ("repo gates", "gate integration")]


def test_compile_python_default_uses_tool_check(monkeypatch, tmp_path):
    team = make_team(tmp_path)
    team.manifest = tmp_path / "team.toml"
    tree = tmp_path / "tree"
    tree.mkdir()
    (tree / "app.py").write_text("pass\n")
    monkeypatch.setattr(cl, "run", Mock(return_value=SimpleNamespace(returncode=2, stderr="No rule to make target 'check'")))
    assert cl.compile_steps(team, tree, ["app"]) == [
        ("type check", f"{cl.HERE}/codeteam-land {team.manifest} tool-check"),
        ("repo gates", "gate integration"),
    ]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
