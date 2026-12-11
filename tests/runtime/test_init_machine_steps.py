import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("role,managed,created", [
    ("designer", False, True), ("designer", True, False), ("reviewer", False, False),
])
def test_make_designer_home(role, managed, created, tmp_path, load_session_module):
    home = tmp_path / "assistants" / "seat"
    lines = []
    t = SimpleNamespace(assistants={"seat": {"role": role}}, managed=lambda n: managed,
                        assistant_home=lambda n: home)
    module = load_session_module("init/make_designer_home", SimpleNamespace(say_line=lines.append))
    module.make_designer_home(t)
    assert home.is_dir() is created
    assert lines == ([f"assistant seat: made its home {home}"] if created else [])


@pytest.mark.parametrize("new,present", [(True, False), (True, True), (False, False)])
def test_halt_new_team(new, present, tmp_path, load_session_module):
    path = tmp_path / "HALTED"
    if present:
        path.write_text("existing halt\n")
    lines = []
    module = load_session_module("init/halt_new_team", SimpleNamespace(say_line=lines.append))
    module.halt_new_team(SimpleNamespace(home=tmp_path), new)
    if new:
        assert path.is_file()
        if present:
            assert path.read_text() == "existing halt\n"
        else:
            assert "codeteam" in path.read_text()
            assert "unhalt" in path.read_text()
        assert lines == [f"halted: {path} (a new team starts halted)"]
    else:
        assert not path.exists()
        assert lines == ["not halted: left as it is (unhalting is Bob's)"]


@pytest.mark.parametrize("case", ["added", "present", "module-missing", "function-missing"])
def test_add_herdr_team(case, load_session_module):
    manifest = "relative/team.toml"
    lines, calls = [], []

    def add_team(path, *, autostart):
        calls.append((path, autostart))
        return case == "added"

    def loop_module(name):
        assert name == "plugin.add_team"
        if case == "module-missing":
            raise ImportError(name)
        return SimpleNamespace() if case == "function-missing" else SimpleNamespace(add_team=add_team)

    host = SimpleNamespace(loop_module=loop_module, say_line=lines.append)
    module = load_session_module("init/add_herdr_team", host)
    result = module.add_herdr_team(manifest)
    if case in ("module-missing", "function-missing"):
        assert result == [f"add {manifest} to ~/.config/herdr/plugins/config/codeteam.v2/teams.toml (loop has no writer yet)"]
        assert lines == []
        assert calls == []
    else:
        assert result == []
        assert calls == [(manifest, False)]
        assert lines == ([f"herdr plugin: added {manifest}"] if case == "added" else
                         [f"herdr plugin: {manifest} already present"])


@pytest.mark.parametrize("land,expected", [
    ({"enabled": True, "v55": True}, [["ensure-ccwuji"], ["install-hook"], ["alpha-install"], ["service", "install"]]),
    ({"enabled": True}, [["install-hook"], ["alpha-install"], ["service", "install"]]),
    (None, []),
], ids=["v55", "v54", "absent"])
def test_land_entries(land, expected, load_session_module):
    module = load_session_module("init/land_entries", SimpleNamespace())
    assert module.land_entries(SimpleNamespace(m={"land": land} if land else {})) == expected
