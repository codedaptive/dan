# codechi:test rit
import json
import os
from pathlib import Path
import shlex

import pytest

from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("session,target,expected", [
    pytest.param("Backporter", "other-root", 0, id="backporter-other-root"),
    pytest.param("Widget", "other-root", 0, id="lane-other-root"),
    pytest.param("Backporter", "other-file", 0, id="backporter-other-design-file"),
    pytest.param("Widget", "other-file", 0, id="lane-other-design-file"),
    pytest.param("Backporter", "other-no-docs", 0, id="backporter-other-root-no-docs"),
    pytest.param("Widget", "other-no-docs", 0, id="lane-other-root-no-docs"),
    pytest.param("Backporter", "team-file", 2, id="backporter-team-design-file"),
    pytest.param("Widget", "team-file", 2, id="lane-team-design-file"),
    pytest.param("Backporter", "unknown-root", 2, id="backporter-unknown-root"),
    pytest.param("Widget", "unknown-root", 2, id="lane-unknown-root"),
    pytest.param("Widget", "plain-root", 0, id="lane-outside-control"),
])
def test_pretool_workshop_other_repo(run_hook, tmp_path, session, target, expected):
    home = tmp_path.resolve() / "home"
    team = home / "devlop/team-example"
    repo = team / "workcrews/Widget/repo-Widget"
    (repo / "docs/design").mkdir(parents=True)
    (repo / "docs/design/x.md").touch()
    (repo / ".git").mkdir()
    scratch = team / "design/Backporter/scratchpad"
    other = scratch / "bp-base"
    (other / "docs/design").mkdir(parents=True)
    (other / "docs/design/x.md").touch()
    (other / ".git").mkdir()
    no_docs = scratch / "bp-git-nodocs"
    (no_docs / ".git").mkdir(parents=True)
    unknown = scratch / "bp-unknown"
    (unknown / "docs/design").mkdir(parents=True)
    (unknown / ".git").write_text("gitdir: /elsewhere/.git/worktrees/bp-base\n")
    plain = scratch / "plain"
    plain.mkdir()
    (team / "team").mkdir()
    (team / "team/team.json").write_text(json.dumps({"lanes": {"Widget": {"path": "."}}}))
    manifest = team / "team.toml"
    manifest.write_text(
        f"worktree_root = {json.dumps(str(team))}\nrepo = {json.dumps(str(repo))}\n"
        'orchestrator_owns = ["docs"]\n'
        'workshop_files = ["docs/design/", "docs/adr/"]\n'
        '[[lanes]]\nname = "Widget"\npath = "."\n'
        '[[assistants]]\nname = "Designer-Dan"\nrole = "designer"\nagent = "repo-designer"\n'
        '[[assistants]]\nname = "Backporter"\nagent = "backporter"\n'
    )
    env = {key: value for key, value in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.update({"HOME": str(home), env_name("CODETEAM_HOME"): str(home / "devlop/codeteam"),
                env_name("CODETEAM_MANIFEST"): str(manifest), env_name("CODETEAM_SESSION"): session})
    if session == "Widget":
        env.update({env_name("CODETEAM_ZONE"): ".", env_name("CODETEAM_SWT"): str(repo)})
    paths = {"other-root": other, "other-file": other / "docs/design/x.md", "other-no-docs": no_docs,
             "team-file": repo / "docs/design/x.md", "unknown-root": unknown, "plain-root": plain}
    options = "" if target.endswith("file") else "-rf "
    command = f"rm {options}{shlex.quote(str(paths[target]))}"
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo)}
    result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env, cwd=repo)
    assert result.returncode == expected, result.stderr
    if expected == 2:
        assert "designer" in result.stderr.lower()
        assert len(result.stderr.splitlines()) == 1
    else:
        assert result.stderr == ""
