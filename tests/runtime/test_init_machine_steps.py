import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("case", ["absent", "success", "failure"])
def test_install_catalog(case, tmp_path, monkeypatch, load_session_module):
    monkeypatch.setenv("HOME", str(tmp_path))
    generator = tmp_path / "dev_docs/simple-machines-docs/shared/agent_catalog/v4/generate.py"
    log = tmp_path / "argv.json"
    t = SimpleNamespace(manifest=tmp_path / "example.toml", root=tmp_path / "team-root")
    lines = []
    host = SimpleNamespace(Path=Path, sys=sys, subprocess=subprocess, say_line=lines.append)
    module = load_session_module("init/install_catalog", host)
    if case != "absent":
        generator.parent.mkdir(parents=True)
        generator.write_text(
            "import json, sys\n"
            f"open({str(log)!r}, 'w').write(json.dumps(sys.argv[1:]))\n"
            + ("print('boom')\nsys.exit(1)\n" if case == "failure" else "")
        )
    command = f"python3 -I {generator} example --install {t.root}"
    if case == "success":
        module.install_catalog(t)
        assert json.loads(log.read_text()) == ["example", "--install", str(t.root)]
        assert lines == [f"agents: generate.py example --install {t.root}: done"]
    else:
        with pytest.raises(SystemExit) as error:
            module.install_catalog(t)
        if case == "absent":
            assert str(error.value) == f"step 8, agents: no catalog generator at {generator}; run: {command}"
        else:
            assert f"run: {command}" in str(error.value)
            assert "boom" in str(error.value)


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


@pytest.mark.parametrize("exit_code", [3])
def test_run_check_team(exit_code, tmp_path, load_session_module):
    script = tmp_path / "bin" / "codeteam-check-team"
    script.parent.mkdir()
    log = tmp_path / "check-argv.json"
    script.write_text("import json, sys\n" + f"open({str(log)!r}, 'w').write(json.dumps(sys.argv[1:]))\n"
                      + f"sys.exit({exit_code})\n")
    t = SimpleNamespace(manifest=tmp_path / "example.toml")
    host = SimpleNamespace(TOOL_DIR=tmp_path, sys=sys, subprocess=subprocess)
    module = load_session_module("init/run_check_team", host)
    assert module.run_check_team(t) == 3
    assert json.loads(log.read_text()) == [str(t.manifest)]


@pytest.mark.parametrize("land_enabled", [True, False], ids=["land-enabled", "land-absent"])
def test_still_to_run(land_enabled, tmp_path, load_session_module):
    host = SimpleNamespace(land_cmd=lambda t: "LAND M")
    for name in ("seam_ccwuji_setup", "seam_install_hook", "seam_alpha_install",
                 "seam_service_install", "seam_herdr_teams"):
        setattr(host, name, getattr(load_session_module(f"init/{name}", host), name))
    module = load_session_module("init/still_to_run", host)
    t = SimpleNamespace(manifest=tmp_path / "example.toml",
                        m={"land": {"enabled": True}} if land_enabled else {})
    herdr = f"add {t.manifest} to ~/.config/herdr/plugins/config/codeteam.v2/teams.toml (loop has no writer yet)"
    expected = [
        "ccwuji setup (land's ensure_ccwuji_repo): it runs on the team's first LAND M wo-cut; land has no eager entry yet",
        "LAND M install-hook", "LAND M alpha-install", "LAND M service install", herdr,
    ] if land_enabled else [herdr]
    assert module.still_to_run(t) == expected


@pytest.mark.parametrize("override", [True, False], ids=["override", "default"])
def test_seed_codegraph(override, tmp_path, monkeypatch, load_session_module):
    path = tmp_path / "checkout"
    log = tmp_path / "seed-argv.json"
    calls = []
    if override:
        stub = tmp_path / "seed-tool"
        stub.write_text(f"#!{sys.executable}\nimport json, sys\n"
                        f"open({str(log)!r}, 'w').write(json.dumps(sys.argv[1:]))\n")
        stub.chmod(0o755)
        monkeypatch.setenv("CODETEAM_SEED_INDEX", str(stub))
        runner = subprocess
    else:
        monkeypatch.delenv("CODETEAM_SEED_INDEX", raising=False)
        runner = SimpleNamespace(run=lambda argv, **kwargs: (
            calls.append(argv) or SimpleNamespace(stdout="", stderr="", returncode=0)))
    host = SimpleNamespace(TOOL_DIR=tmp_path, os=os, subprocess=runner, say_line=lambda line: None,
                           warn=lambda line: None)
    module = load_session_module("worktrees/seed_codegraph", host)
    module.seed_codegraph(path)
    if override:
        assert log.exists(), "the override seed tool was not run"
        assert json.loads(log.read_text()) == [str(path)]
    else:
        assert calls == [[str(tmp_path / "bin" / "codeteam-seed-index"), str(path)]]
