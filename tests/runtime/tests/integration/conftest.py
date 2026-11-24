import importlib.machinery
import importlib.util
import json
from pathlib import Path
import pwd
import shutil
import subprocess
import sys
from unittest.mock import Mock

import pytest


@pytest.fixture(scope="module")
def tool_environment(tmp_path_factory):
    root = tmp_path_factory.mktemp("tool-versions")
    checkout = root / "checkout"
    session = checkout / "bin" / "land_v55" / "session"
    session.mkdir(parents=True)
    source = Path(__file__).resolve().parents[4] / "bin"
    (checkout / "share").mkdir()
    shutil.copy2(source.parent / "share" / "codeteam_find_tool.py", checkout / "share")
    shutil.copy2(source / "codeteam-check-team", checkout / "bin")
    shutil.copy2(source / "land_v55" / "session" / "_tool_load.py", session)
    shutil.copytree(source / "land_v55" / "session" / "check_team", session / "check_team",
                    ignore=shutil.ignore_patterns("__pycache__"))

    home = root / "home"
    teams = checkout / "teams"
    decoys = home / "devlop" / "codeteam" / "teams"
    teams.mkdir()
    decoys.mkdir(parents=True)
    git = shutil.which("git")
    for team, tags in {
        "tessera": ("keep/v54/x", "keep/v54/y"),
        "temperare": ("v0.2.0", "v0.3.0", "v0.10.0"),
        "mortar": ("v0.1.0", "v0.2.0"),
        "tensile": ("v0.1.0",),
        "decoy-mortar": ("v9.9.9",),
    }.items():
        repo = root / team
        repo.mkdir()
        subprocess.run([git, "init", "-q", str(repo)], check=True)
        subprocess.run(
            [git, "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
             "-c", "commit.gpgsign=false", "commit", "-q", "--allow-empty", "-m", "initial"],
            check=True,
        )
        for tag in tags:
            subprocess.run([git, "-C", str(repo), "tag", tag], check=True)
        if team != "decoy-mortar":
            (teams / f"{team}.toml").write_text(f"repo = {json.dumps(str(repo))}\n")
            decoy_repo = root / "decoy-mortar" if team == "mortar" else repo
            (decoys / f"{team}.toml").write_text(f"repo = {json.dumps(str(decoy_repo))}\n")

    for name in ("no-version", "not-installed", "version-read"):
        tools = root / name
        tools.mkdir()
        (tools / "git").symlink_to(git)
        versions = {
            "tm": "temperare 0.3.0 (unknown)",
            "mr": "mortar 0.2.0 unknown",
            "ts": "0.1.0 (df520cedd765)",
        }
        if name == "no-version":
            versions["tn"] = "tn: no such flag"
        if name == "version-read":
            versions["tn"] = "tn 0.1.0"
        for cmd, version in versions.items():
            script = tools / cmd
            script.write_text(f"#!/bin/sh\necho '{version}'\n")
            script.chmod(0o755)
    return checkout, home, root


@pytest.fixture
def tool_module(tool_environment, request, monkeypatch, tmp_path):
    checkout, home, root = tool_environment
    scenario = request.param
    tools = root / ("not-installed" if scenario in ("local-bin", "no-home") else scenario)
    if scenario == "local-bin":
        home = tmp_path / "home"
        local_bin = home / ".local" / "bin"
        local_bin.mkdir(parents=True)
        tn = local_bin / "tn"
        tn.write_text("#!/bin/sh\necho 'tn 0.1.0'\n")
        tn.chmod(0o755)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("PATH", f"{tools}:/usr/bin:/bin")
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    loader = importlib.machinery.SourceFileLoader("check_team_under_test", str(checkout / "bin" / "codeteam-check-team"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    if scenario == "no-home":
        local_bin = tmp_path / "~" / ".local" / "bin"
        local_bin.mkdir(parents=True)
        tn = local_bin / "tn"
        tn.write_text("#!/bin/sh\n: > marker\necho 'tn 0.1.0'\n")
        tn.chmod(0o755)
        monkeypatch.chdir(tmp_path)
        monkeypatch.delenv("HOME")
        monkeypatch.setattr(pwd, "getpwuid", Mock(side_effect=KeyError))
    return module, root / "decoy-mortar", home / ".local" / "bin", tmp_path / "marker"
