from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES
import json
import os
from pathlib import Path
import shlex

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/harness-guard.py"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """The folders and manifest, built once for the module; harness puts back what a case changes."""
    base = tmp_path_factory.mktemp("harness-words").resolve()
    paths = {name: base / name for name in ("R", "S", "W", "O", "home")}
    for path in paths.values():
        path.mkdir()
    git_dir = paths["S"] / "repo" / ".git"
    git_dir.mkdir(parents=True)
    (git_dir / "HEAD").write_text("ref: refs/heads/main\n")
    (git_dir / "objects").mkdir()
    (git_dir / "refs").mkdir()
    paths["Q"] = paths["S"] / "repo" / "sub"
    paths["Q"].mkdir()
    paths["P"] = paths["S"] / "repo" / "fake"
    (paths["P"] / ".git").mkdir(parents=True)
    manifest = base / "moot.toml"
    manifest.write_text(f'product = "moot"\nworktree_root = "{paths["W"]}"\n')
    env = {key: value for key, value in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "HERDR_", "GIT_"))}
    env.pop("NOPE_UNSET_VAR", None)
    env.update(HOME=str(paths["home"]), **{env_name('CODETEAM_MANIFEST'): str(manifest)}, **{env_name('CODETEAM_HOME'): str(paths["R"])})
    return paths, env


@pytest.fixture
def harness(built):
    paths, env = built
    for name in ("{a,b}", "a", "b"):
        folder = paths["O"] / name
        if folder.is_symlink():
            folder.unlink()
        elif folder.exists():
            folder.rmdir()
    return paths, dict(env)


def guard_decision(run_hook, harness, command):
    paths, env = harness
    result = run_hook(HOOK, input=json.dumps({
        "tool_name": "Bash",
        "tool_input": {"command": command.format(**{key: shlex.quote(str(path)) for key, path in paths.items()})},
        "cwd": str(paths["O"]),
    }), env=env)
    assert result.returncode == 0, result.stderr
    output = json.loads(result.stdout) if result.stdout.strip() else {}
    return output.get("hookSpecificOutput", {}).get("permissionDecision", "allow")
