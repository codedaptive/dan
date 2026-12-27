import json
import os
from pathlib import Path

from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


def pretool_untracked(run_hook, tmp_path, command, path, ignored):
    home = tmp_path / "home"
    whole = home / "devlop/team-whole"
    root = whole / "workcrews/whole/swt"
    (root / ".git").mkdir(parents=True)
    (whole / "team").mkdir()
    (whole / "team/team.json").write_text(json.dumps({"lanes": {"whole": {"path": "."}}}))
    (whole / "team.toml").write_text('orchestrator_owns = ["private", "keep/secret"]\n')
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    (root / path).write_text("private\n")
    (root / "source").write_text("source\n")
    if ignored:
        (root / ".gitignore").write_text("private\n")
    env = {key: value for key, value in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON"))}
    env.update({"HOME": str(home), env_name("CODETEAM_HOME"): str(home / "devlop/codeteam"),
                env_name("CODETEAM_SESSION"): "whole", env_name("CODETEAM_ZONE"): ".",
                env_name("CODETEAM_SWT"): str(root), env_name("CODETEAM_MANIFEST"): str(whole / "team.toml")})

    def configure(ctx):
        git = ctx.ports.git
        git.remove_files(str(root), (path,), index_only=True)
        git.commit(str(root), "fixture")

    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(root)}
    return run_hook(HOOK, ["pretool"], input=json.dumps(payload), env=env, configure=configure)
