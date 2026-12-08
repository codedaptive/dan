"""RIT joining v2 CLI main/cmd_say with shared mail_route.route_away and its outbox."""
import json
import os
import platform
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest


@pytest.mark.parametrize("manifest_kind", ["bare-team-link", "scratch-namesake"])
def test_say_routes_only_the_real_team_manifest(tmp_path: Path, manifest_kind: str) -> None:
    """A bare team alias reaches its remote queue; an unrelated namesake reaches only its local store."""
    source = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="mail-route-rit-", dir=tmp_path) as directory:
        root = Path(directory)
        home = root / "home"
        tool = home / "devlop/tool"
        (tool / "teams").mkdir(parents=True)
        # Relocate the real entry point so its teams/ lookup cannot see the installed teams.
        shutil.copytree(source / "v2", tool / "v2", ignore=shutil.ignore_patterns("tests", "__pycache__"))
        for name in ("bin", "share"):
            (tool / name).symlink_to(source / name, target_is_directory=True)
        team_name = "mailroute-rit"
        team = home / "devlop" / f"team-{team_name}"
        actual = team / "team/manifest" / f"{team_name}.toml"
        actual.parent.mkdir(parents=True)
        manifest_text = (
            f"product = {json.dumps(team_name)}\nrepo = {json.dumps(str(root))}\n"
            f"base = \"main\"\nworktree_root = {json.dumps(str(team))}\nlocal_only = true\n"
        )
        actual.write_text(manifest_text)
        (team / "team/team.json").write_text(json.dumps({"lanes": {}}))
        alias = tool / "teams" / f"{team_name}.toml"
        alias.symlink_to(actual)
        scratch = root / "scratch" / f"{team_name}.toml"
        scratch.parent.mkdir()
        scratch.write_text(manifest_text)
        hosts = {
            "machines": {
                "here": {"local_name": platform.node().split(".")[0], "ssh": "unused@here.invalid"},
                "elsewhere": {"local_name": "never-contacted-rit", "ssh": "unused@elsewhere.invalid"},
            },
            "teams": {team_name: "elsewhere"},
        }
        (home / "devlop/.codeteam-hosts.json").write_text(json.dumps(hosts))
        env = {key: value for key, value in os.environ.items()
               if not key.startswith(("CODETEAM_", "CT_", "HERDR_", "GIT_", "JJ_", "PYTHON"))
               and key != "SSH_AUTH_SOCK"}
        env.update(HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"),
                   TMPDIR=str(root), PYTHONDONTWRITEBYTECODE="1")
        target = team_name if manifest_kind == "bare-team-link" else str(scratch)
        arguments = ["say", target, "general", "codeteam", "NOTE", "codeteam", "route-rit-message", "--no-wake"]
        result = subprocess.run([sys.executable, "-I", str(tool / "v2/bin/codeteam2"), *arguments],
                                cwd=root, env=env, text=True, capture_output=True)
        assert result.returncode == 0, result.stdout + result.stderr
        outbox = home / "devlop/.codeteam-mail-outbox"
        queued = list(outbox.glob("*.json"))
        database = team / "team/v2/messages.db"
        if manifest_kind == "bare-team-link":
            assert len(queued) == 1
            entry = json.loads(queued[0].read_text())
            assert entry["to"] == "elsewhere"
            assert entry["program"] == "devlop/tool/v2/bin/codeteam2"
            assert entry["args"] == arguments
            assert not database.exists()
        else:
            assert queued == []
            assert database.is_file()
            with sqlite3.connect(database) as connection:
                rows = connection.execute("SELECT body FROM messages").fetchall()
            assert rows == [("route-rit-message",)]
