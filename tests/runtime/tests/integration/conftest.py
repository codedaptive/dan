import json
import shutil
import subprocess

import pytest


@pytest.fixture(scope="module")
def tool_environment(tmp_path_factory):
    root = tmp_path_factory.mktemp("tool-versions")
    home = root / "home"
    teams = home / "devlop" / "codeteam" / "teams"
    teams.mkdir(parents=True)
    tools = root / "bin"
    tools.mkdir()
    git = shutil.which("git")
    (tools / "git").symlink_to(git)

    for team, tags in {
        "tessera": ("keep/v54/x", "keep/v54/y"),
        "temperare": ("v0.2.0", "v0.3.0", "v0.10.0"),
        "mortar": ("v0.1.0", "v0.2.0"),
        "tensile": (),
    }.items():
        repo = root / team
        repo.mkdir()
        subprocess.run([git, "init", "-q", str(repo)], check=True)
        subprocess.run(
            [git, "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
             "commit", "-q", "--allow-empty", "-m", "initial"],
            check=True,
        )
        for tag in tags:
            subprocess.run([git, "-C", str(repo), "tag", tag], check=True)
        (teams / f"{team}.toml").write_text(f"repo = {json.dumps(str(repo))}\n")

    for cmd, version in {
        "tm": "temperare 0.3.0 (unknown)",
        "mr": "mortar 0.2.0 unknown",
        "ts": "0.1.0 (df520cedd765)",
    }.items():
        script = tools / cmd
        script.write_text(f"#!/bin/sh\necho '{version}'\n")
        script.chmod(0o755)
    return home, tools
