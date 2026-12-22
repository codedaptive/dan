# codechi:test zit
from dan.runtime.init import plan, provision
from io import StringIO
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("role,managed,created", [
    ("designer", False, True), ("designer", True, False), ("reviewer", False, False),
])
def test_make_designer_home(role, managed, created, tmp_path, shared_files):
    home = tmp_path / "assistants" / "seat"
    output = StringIO()
    t = SimpleNamespace(assistants={"seat": {"role": role}}, managed=lambda n: managed,
                        assistant_home=lambda n: home)
    session = SimpleNamespace(ports=SimpleNamespace(stdout=lambda: output, files=shared_files))
    provision.make_designer_home(session, t)
    assert shared_files.is_dir(home) is created
    assert [line.strip() for line in output.getvalue().splitlines()] == ([f"assistant seat: made its home {home}"] if created else [])


@pytest.mark.parametrize("new,present", [(True, False), (True, True), (False, False)])
def test_halt_new_team(new, present, tmp_path, shared_files):
    path = tmp_path / "HALTED"
    if present:
        shared_files.write_text(path, "existing halt\n")
    output = StringIO()
    session = SimpleNamespace(ports=SimpleNamespace(stdout=lambda: output, files=shared_files))
    provision.halt_new_team(session, SimpleNamespace(home=tmp_path), new)
    if new:
        assert shared_files.info(path).is_file
        if present:
            assert shared_files.read_text(path) == "existing halt\n"
        else:
            assert "codeteam" in shared_files.read_text(path)
            assert "unhalt" in shared_files.read_text(path)
        assert [line.strip() for line in output.getvalue().splitlines()] == [f"halted: {path} (a new team starts halted)"]
    else:
        assert not shared_files.exists(path)
        assert [line.strip() for line in output.getvalue().splitlines()] == ["not halted: left as it is (unhalting is Bob's)"]


@pytest.mark.parametrize("case", ["added", "present", "module-missing", "function-missing"])
def test_add_herdr_team(case):
    manifest = "relative/team.toml"
    output, calls = StringIO(), []

    def add_team(path, *, autostart):
        calls.append((path, autostart))
        return case == "added"

    def plugin_writer():
        if case == "module-missing":
            raise ImportError("plugin_ports")
        if case == "function-missing":
            raise AttributeError("register")
        return add_team

    session = SimpleNamespace(ports=SimpleNamespace(stdout=lambda: output, plugin_writer=plugin_writer))
    result = provision.add_herdr_team(session, manifest)
    if case in ("module-missing", "function-missing"):
        assert result == [f"add {manifest} to ~/.config/herdr/plugins/config/codeteam.v2/teams.toml (loop has no writer yet)"]
        assert [line.strip() for line in output.getvalue().splitlines()] == []
        assert calls == []
    else:
        assert result == []
        assert calls == [(manifest, False)]
        assert [line.strip() for line in output.getvalue().splitlines()] == ([f"herdr plugin: added {manifest}"] if case == "added" else
                         [f"herdr plugin: {manifest} already present"])


@pytest.mark.parametrize("land,expected", [
    ({"enabled": True, "v55": True}, [["ensure-ccwuji"], ["install-hook"], ["alpha-install"], ["service", "install"]]),
    ({"enabled": True, "v55": False}, [["install-hook"], ["alpha-install"], ["service", "install"]]),
    ({"enabled": True, "v55": "true"}, [["install-hook"], ["alpha-install"], ["service", "install"]]),
    (None, []),
], ids=["v55", "v54", "v55-string", "absent"])
def test_land_entries(land, expected):
    assert plan.land_entries(SimpleNamespace(m={"land": land} if land else {})) == expected
