import importlib.machinery
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


@pytest.fixture(scope="module")
def tool_environment(tmp_path_factory):
    root = tmp_path_factory.mktemp("tool-versions")
    checkout = root / "checkout"
    session = checkout / "bin" / "land_v55" / "session"
    session.mkdir(parents=True)
    source = Path(__file__).resolve().parents[4] / "bin"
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
def tool_module(tool_environment, request, monkeypatch):
    checkout, home, root = tool_environment
    tools = root / request.param
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("PATH", f"{tools}:/usr/bin:/bin")
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    loader = importlib.machinery.SourceFileLoader("check_team_under_test", str(checkout / "bin" / "codeteam-check-team"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module, root / "decoy-mortar"
