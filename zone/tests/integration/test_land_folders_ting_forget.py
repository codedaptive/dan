# codechi:test zit
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.folders.cut import wo_cut_folder
from dan.landing.folders.remove import cmd_folder_remove
from dan.paths.wuji import ccwuji_binary
from dan.program.landing import open_landing


@pytest.mark.parametrize("case", ["exact", "sibling", "parent", "linked"])
def test_folder_remove_preserves_ting_registrations(tmp_path, monkeypatch, capsys, case):
    binary = shutil.which(ccwuji_binary(os.path.expanduser, os.path.exists))
    if binary is None:
        pytest.skip("ccwuji is unavailable at the path used by the Wuji port")
    home = tmp_path / "home"
    local_bin = home / ".local/bin"
    local_bin.mkdir(parents=True)
    (local_bin / "ccwuji").symlink_to(binary)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("PATH", "/usr/bin:/bin:/usr/sbin:/sbin")
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", "CCDAN_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    repo = tmp_path / "repo"
    (repo / "app").mkdir(parents=True)
    (repo / "app/file").write_text("base\n")
    (repo / "Makefile").write_text("clean:\n\t@true\n")
    (repo / ".gitignore").write_text(".ccting/\n")
    for args in (("init", "-b", "main"), ("config", "user.name", "Test"),
                 ("config", "user.email", "test@example.invalid"), ("add", "."),
                 ("commit", "-m", "base"), ("branch", "integration")):
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path))}\n'
                        'base = "main"\n[land]\nenabled = true\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    team = ports.team(manifest)
    find_tool = ports.find_tool
    ports.find_tool = lambda name: (None, ()) if name == "ccting" else find_tool(name)
    folder = wo_cut_folder(ports, team, "app", "TING", None)
    if case == "linked":
        target = tmp_path / "target"
        os.rename(folder, target)
        folder.symlink_to(target, target_is_directory=True)
        (target / "contents").write_text("preserved")
    root = {"exact": folder, "sibling": tmp_path / "sibling", "parent": folder.parent,
            "linked": tmp_path / "target"}[case].resolve()
    index = root / ".ccting/ccting.db"
    index.parent.mkdir(parents=True, exist_ok=True)
    index.write_text("index preserved")
    log = tmp_path / "ting-calls"
    stub = tmp_path / "ccting"
    stub.write_text(f"#!{sys.executable}\n"
                    "import json, os, sys\n"
                    "with open(os.environ['TING_LOG'], 'a') as f:\n"
                    "    f.write(json.dumps(sys.argv[1:]) + '\\n')\n"
                    "if sys.argv[1:] == ['project', 'list', '--json']:\n"
                    "    print(os.environ['TING_PROJECTS'])\n")
    stub.chmod(0o755)
    monkeypatch.setenv("TING_LOG", str(log))
    monkeypatch.setenv("TING_PROJECTS", json.dumps({"projects": [{"root": str(root)}]}))
    ports.find_tool = lambda name: (str(stub), ()) if name == "ccting" else find_tool(name)
    args = SimpleNamespace(wo="TING", drop=True, force=True, reason="test")
    if case == "linked":
        with pytest.raises(SystemExit) as refused:
            cmd_folder_remove(ports, team, args)
        assert refused.value.code == 1
    else:
        cmd_folder_remove(ports, team, args)
    calls = [json.loads(line) for line in log.read_text().splitlines()]
    assert not any(call[0] == "uninit" for call in calls)
    assert calls[0] == ["project", "list", "--json"]
    if case == "exact":
        assert calls[1:] == [["project", "remove", str(folder)]]
    else:
        assert calls[1:] == []
        assert index.read_text() == "index preserved"
    if case == "linked":
        assert (target / "contents").read_text() == "preserved"
        assert folder.is_symlink()
    else:
        assert not folder.exists()
    stderr = capsys.readouterr().err
    line = f"ccting {folder}: left {root} registered\n"
    if case == "linked":
        assert f"{folder} is not a folder" in stderr
    if case in ("parent", "linked"):
        assert line in stderr
    else:
        assert line not in stderr
