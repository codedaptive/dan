# codechi:test rit
from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES
import json
import os
from pathlib import Path
import shlex

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("session,tool,command,workshop,agent_id,expected,path_in_stderr", [
    pytest.param("orc", "Edit", "docs/design/x.md", True, "", 2, "absolute", id="orc-edit-design"),
    pytest.param("orc", "Write", "docs/adr/0001-x.md", True, "", 2, "absolute", id="orc-write-adr"),
    pytest.param("orc", "Bash", "tee docs/design/x.md", True, "", 2, "absolute", id="orc-tee-design"),
    pytest.param("orc", "Bash", "git add docs/design/x.md", True, "", 2, "relative", id="orc-git-add-design"),
    pytest.param("Widget", "Edit", "docs/design/x.md", True, "", 2, "absolute", id="lane-edit-design"),
    pytest.param("Kong", "Edit", "docs/design/x.md", True, "", 2, "absolute", id="kong-edit-design"),
    pytest.param("Nagatha", "Edit", "docs/design/x.md", True, "", 2, "absolute", id="nagatha-edit-design"),
    pytest.param("Designer-Dan", "Edit", "docs/design/x.md", True, "", 0, "", id="designer-edit-design"),
    pytest.param("Designer-Dan", "Edit", "docs/design/x.md", True, "a1", 0, "", id="designer-subagent"),
    pytest.param("orc", "Edit", "docs/other.md", True, "", 0, "", id="orc-edit-other"),
    pytest.param("orc", "Edit", "docs/design/x.md", False, "", 0, "", id="orc-no-workshop"),
    pytest.param("Kong", "Edit", "docs/design/x.md", False, "", 0, "", id="kong-no-workshop"),
    pytest.param("orc", "Bash", "git restore docs/design/x.md", True, "", 2, "", id="orc-restore-design"),
    pytest.param("Widget", "Bash", "git checkout HEAD -- docs/adr/0001.md", True, "", 2, "", id="lane-checkout-adr"),
    pytest.param("orc", "Bash", "rm -rf docs", True, "", 2, "", id="orc-rm-docs"),
    pytest.param("orc", "Bash", "git rm -r docs", True, "", 2, "", id="orc-git-rm-docs"),
    pytest.param("orc", "Bash", "mv docs old-docs", True, "", 2, "", id="orc-mv-docs"),
    pytest.param("orc", "Bash", "git restore docs/README.md", True, "", 0, "", id="orc-restore-readme"),
    pytest.param("orc", "Bash", "git rm -r .", True, "", 2, "", id="orc-git-rm-root"),
    pytest.param("Widget", "Bash", "rm {team}/wo/Widget/stray.sh", True, "", 0, "", id="position-lane-stray"),
    pytest.param("orc", "Bash", "rm {team}/wo/Widget/stray.sh", True, "", 0, "", id="position-orc-stray"),
    pytest.param("Widget", "Bash", "rm -rf {team}/wo/Widget/request", True, "", 2, "", id="position-lane-real-worktree"),
    pytest.param("orc", "Bash", "git restore .", True, "", 2, "", id="orc-restore-root"),
    pytest.param("orc", "Bash", "git checkout HEAD -- .", True, "", 2, "", id="orc-checkout-root"),
    pytest.param("orc", "Bash", "mv docs/design elsewhere", True, "", 2, "", id="orc-mv-design"),
    pytest.param("orc", "Bash", "mv x docs/", True, "", 0, "", id="orc-mv-to-docs"),
    pytest.param("orc", "Bash", "rm -rf docs/*", True, "", 2, "", id="orc-rm-docs-glob"),
    pytest.param("orc", "Bash", "rm -rf .", True, "", 2, "", id="orc-rm-root"),
    pytest.param("Designer-Dan", "Bash", "git restore docs/design/x.md", True, "", 0, "", id="designer-restore-design"),
    pytest.param("Designer-Dan", "Bash", "rm -rf docs", True, "", 0, "", id="designer-rm-docs"),
    pytest.param("Designer-Dan", "Bash", "git rm -r docs", True, "", 0, "", id="designer-git-rm-docs"),
    pytest.param("Designer-Dan", "Bash", "mv docs old-docs", True, "", 0, "", id="designer-mv-docs"),
    pytest.param("orc", "Bash", "rm -rf docs", False, "", 0, "", id="orc-rm-docs-no-workshop"),
    pytest.param("orc", "Bash", "git restore docs/design/x.md", False, "", 0, "", id="orc-restore-no-workshop"),
    pytest.param("Widget", "Bash", "rm -rf {team}/wo/Widget/plain-dir", True, "", 2, "", id="position-lane-plain-dir"),
    pytest.param("Widget", "Bash", "rm -rf {team}/wo/Widget/empty-dir", True, "", 0, "", id="position-lane-empty-dir"),
    pytest.param("Widget", "Bash", "rm -rf {team}/wo/Widget/stray-dir", True, "", 0, "", id="position-lane-stray-dir"),
    pytest.param("Widget", "Bash", "git checkout HEAD -- docs/adr/0001.md", False, "", 0, "", id="lane-checkout-no-workshop"),
    pytest.param("orc", "Bash", "rm -rf .", False, "", 0, "", id="orc-rm-root-no-workshop"),
    pytest.param("Widget", "Bash", "rm -rf {team}/wo/Widget/glob-dir", ["docs/*.md"], "", 2, "", id="position-lane-glob-dir-match"),
    pytest.param("Widget", "Bash", "rm -rf {team}/wo/Widget/glob-dir-plain", ["docs/*.md"], "", 0, "", id="position-lane-glob-dir-no-match"),
    pytest.param("Designer-Dan", "Bash", "rm -rf {team}/wo/Widget/glob-dir", ["docs/*.md"], "", 0, "", id="designer-glob-dir-match"),
    pytest.param("orc", "Bash", "rm -rf docs", ["*.md"], "", 2, "", id="orc-rm-docs-glob-workshop"),
    pytest.param("orc", "Bash", "rm -rf docs/design", ["docs/*.md"], "", 2, "", id="orc-rm-design-glob-workshop"),
    pytest.param("orc", "Bash", "rm -rf docs/design", ["docs/*.txt"], "", 0, "", id="orc-rm-design-glob-no-match"),
])
def test_pretool_workshop_files(run_hook, tmp_path, session, tool, command, workshop, agent_id, expected, path_in_stderr):
    home = tmp_path.resolve() / "home"
    team = home / "devlop/team-example"
    repo = team / "workcrews/Widget/repo-Widget"
    (repo / "docs/design").mkdir(parents=True)
    (repo / "docs/adr").mkdir()
    (repo / "docs/design/x.md").touch()
    (repo / "docs/adr/0001.md").touch()
    (repo / "docs/other.md").touch()
    (repo / "x").touch()
    (team / "team").mkdir()
    (team / "team/team.json").write_text(json.dumps({"lanes": {"Widget": {"path": "."}}}))
    manifest = team / "team.toml"
    manifest.write_text(
        f"worktree_root = {json.dumps(str(team))}\nrepo = {json.dumps(str(repo))}\n"
        'orchestrator_owns = ["docs"]\n'
        + (f'workshop_files = {json.dumps(workshop)}\n' if isinstance(workshop, list)
           else 'workshop_files = ["docs/design/", "docs/adr/"]\n' if workshop else "")
        + '[[lanes]]\nname = "Widget"\npath = "."\n'
        '[[assistants]]\nname = "Designer-Dan"\nrole = "designer"\nagent = "repo-designer"\n'
        '[[assistants]]\nname = "Kong"\nagent = "spec-guard"\n'
        '[[assistants]]\nname = "Nagatha"\nagent = "integration-builder"\n'
    )
    env = {key: value for key, value in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.update({"HOME": str(home), env_name('CODETEAM_HOME'): str(home / "devlop/codeteam"),
                env_name('CODETEAM_MANIFEST'): str(manifest), env_name('CODETEAM_SESSION'): session})
    if session == "Widget":
        env.update({env_name('CODETEAM_ZONE'): ".", env_name('CODETEAM_SWT'): str(repo)})
    (repo / ".git").mkdir()
    if "{team}" in command:
        lane = team / "wo/Widget"
        lane.mkdir(parents=True)
        if command.endswith("/request"):
            (lane / "request").mkdir()
            (lane / "request/.git").write_text(f"gitdir: {repo}/.git/worktrees/request\n")
            (lane / "request/docs/design").mkdir(parents=True)
            (lane / "request/docs/design/x.md").touch()
        elif command.endswith("/plain-dir"):
            (lane / "plain-dir/docs/design").mkdir(parents=True)
            (lane / "plain-dir/docs/design/x.md").touch()
        elif command.endswith("/empty-dir"):
            (lane / "empty-dir").mkdir()
        elif command.endswith("/stray-dir"):
            (lane / "stray-dir").mkdir()
            (lane / "stray-dir/x.txt").touch()
        elif command.endswith("/glob-dir"):
            (lane / "glob-dir/docs").mkdir(parents=True)
            (lane / "glob-dir/docs/x.md").touch()
        elif command.endswith("/glob-dir-plain"):
            (lane / "glob-dir-plain/docs").mkdir(parents=True)
            (lane / "glob-dir-plain/docs/y.txt").touch()
        else:
            (lane / "stray.sh").touch()
        command = command.replace("{team}", shlex.quote(str(team)))
    tool_input = {"command": command} if tool == "Bash" else {"file_path": str(repo / command)}
    payload = {"tool_name": tool, "tool_input": tool_input, "cwd": str(repo)}
    if agent_id:
        payload.update({"agent_id": agent_id, "agent_type": "general-purpose"})
    result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env, cwd=repo)
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == expected
    if expected == 2:
        assert "designer" in result.stderr.lower()
        if command.endswith("/wo/Widget/request"):
            assert "workshop" in result.stderr.lower()
        assert len(result.stderr.splitlines()) == 1
        if path_in_stderr:
            path = command.split()[-1]
            assert (str(repo / path) if path_in_stderr == "absolute" else path) in result.stderr
    else:
        assert result.stderr == ""
