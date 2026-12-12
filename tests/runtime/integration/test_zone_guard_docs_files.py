import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("session,tool,path,command,kind,docs,expected,workshop", [
    pytest.param("Widget", "Edit", "docs/reference/SPEC.md", "", "request", "", 2, False, id="lane-edit-spec"),
    pytest.param("Widget", "Write", "zone/docs/INTERFACE.md", "", "request", "", 2, False, id="lane-write-interface"),
    pytest.param("Widget", "Bash", "zone/docs/INTERFACE.md", "tee", "request", "", 2, False, id="lane-tee-interface"),
    pytest.param("Widget", "Bash", "docs/reference/SPEC.md", "git-add", "request", "", 2, False, id="lane-git-add-spec"),
    pytest.param("Widget", "Bash", "docs/reference/SPEC.md", "git checkout HEAD -- docs/reference/SPEC.md", "request", "", 2, False, id="lane-checkout-spec"),
    pytest.param("Widget", "Bash", "zone/docs/INTERFACE.md", "git restore --source HEAD~1 zone/docs/INTERFACE.md", "request", "", 2, False, id="lane-restore-interface"),
    pytest.param("Widget", "Bash", "SPEC.md", "git restore --source HEAD~1 -- SPEC.md", "request", "", 2, False, id="lane-restore-root-spec"),
    pytest.param("Widget", "Bash", "zone/docs", "rm -r zone/docs", "request", "", 2, False, id="lane-rm-docs-dir"),
    pytest.param("Widget", "Bash", "docs/reference", "rm -r docs/reference", "request", "", 2, False, id="lane-rm-spec-folder"),
    pytest.param("Docs", "Bash", "docs/reference", "rm -r docs/reference", "request", "Docs", 0, False, id="docs-rm-spec-folder"),
    pytest.param("Docs", "Bash", "zone/docs/INTERFACE.md", "git restore --source HEAD~1 zone/docs/INTERFACE.md", "request", "Docs", 2, False, id="docs-restore-interface"),
    pytest.param("Docs", "Bash", "zone/docs", "rm -r zone/docs", "request", "Docs", 2, False, id="docs-rm-docs-dir"),
    pytest.param("Docs", "Bash", "zone/docs/INTERFACE.md", "tee", "request", "Docs", 2, False, id="rework-docs-tee-interface"),
    pytest.param("Docs", "Bash", "zone/docs/INTERFACE.md", "patch zone/docs/INTERFACE.md /tmp/nonexistent-staff-workshop.diff", "request", "Docs", 2, False, id="r3-docs-patch-interface"),
    pytest.param("Docs", "Bash", "zone/docs/SPEC.md", "patch zone/docs/SPEC.md /tmp/nonexistent-staff-workshop.diff", "request", "Docs", 0, False, id="r3-docs-patch-spec"),
    pytest.param("Kong", "Bash", "zone/docs/SPEC.md", "patch zone/docs/SPEC.md /tmp/nonexistent-staff-workshop.diff", "request", "Docs", 2, False, id="r3-kong-patch-spec-no-workshop"),
    pytest.param("Kong", "Bash", "zone/docs/SPEC.md", 'echo "x > zone/docs/SPEC.md', "request", "", 2, False, id="rework-kong-unclosed-spec"),
    pytest.param("Designer-Dan", "Bash", "zone/docs/INTERFACE.md", "git restore --source HEAD~1 zone/docs/INTERFACE.md", "request", "", 0, False, id="designer-restore-interface"),
    pytest.param("Designer-Dan", "Bash", "zone/docs", "rm -r zone/docs", "request", "", 0, False, id="designer-rm-docs-dir"),
    pytest.param("Widget", "Bash", "zone/docs/x.py", "git restore zone/docs/x.py", "request", "", 0, False, id="lane-restore-code"),
    pytest.param("Widget", "Edit", "README.md", "", "request", "", 0, False, id="lane-readme"),
    pytest.param("Widget", "Edit", "docs/reference/SPEC.md", "", "zone", "", 0, False, id="zone-folder-spec"),
    pytest.param("Designer-Dan", "Edit", "docs/reference/SPEC.md", "", "request", "", 0, False, id="designer-spec"),
    pytest.param("Docs", "Edit", "docs/reference/SPEC.md", "", "request", "Docs", 0, False, id="docs-spec"),
    pytest.param("Docs", "Edit", "docs/reference/SPEC.md", "", "request", "role-only", 2, False, id="docs-name-not-identity"),
    pytest.param("Scribe", "Edit", "docs/reference/SPEC.md", "", "request", "Scribe", 0, False, id="scribe-spec"),
    pytest.param("Widget", "Edit", "docs/reference/SPEC.md", "", "request", "none", 2, False, id="no-docs-entry"),
    pytest.param("Kong", "Edit", "docs/reference/SPEC.md", "", "request", "", 2, False, id="non-lane-spec"),
    pytest.param("Kong", "Bash", "docs/reference/SPEC.md", "echo x > docs/reference/SPEC.md", "request", "", 2, False, id="kong-redirect-spec"),
    pytest.param("Docs", "Edit", "docs/design/SPEC-x.md", "", "request", "Docs", 0, True, id="docs-workshop"),
    pytest.param("Widget", "Edit", "docs/design/SPEC-x.md", "", "request", "Docs", 2, True, id="lane-workshop"),
    pytest.param("Docs", "Edit", "docs/reference/SPEC.md", "", "request", "uppercase", 0, False, id="docs-agent-case"),
])
def test_pretool_docs_files(tmp_path, session, tool, path, command, kind, docs, expected, workshop):
    home = tmp_path.resolve() / "home"
    team = home / "devlop/team-example"
    repo = team / "repo"
    folder = team / ("zwt/Widget" if kind == "zone" else "wo/Widget/request-one")
    repo.mkdir(parents=True)
    folder.parent.mkdir(parents=True)
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.update(HOME=str(home), CODETEAM_HOME=str(home / "devlop/codeteam"),
               CODETEAM_MANIFEST=str(team / "team.toml"), CODETEAM_SESSION=session,
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.invalid",
               GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.invalid")
    if session == "Widget":
        env.update(CODETEAM_ZONE=".", CODETEAM_SWT=str(team / "workcrews/Widget/swt"))
    (team / "team").mkdir()
    (team / "team/team.json").write_text(json.dumps({"lanes": {"Widget": {"path": "."}, "Other": {"path": "other"}}}))
    manifest = (f"worktree_root = {json.dumps(str(team))}\nrepo = {json.dumps(str(repo))}\n"
                + ('workshop_files = ["docs/design/"]\n' if workshop else "")
                + '[[lanes]]\nname = "Widget"\npath = "."\n[[lanes]]\nname = "Other"\npath = "other"\n'
                + '[[assistants]]\nname = "Designer-Dan"\nrole = "designer"\nagent = "repo-designer"\n'
                + '[[assistants]]\nname = "Kong"\nagent = "spec-guard"\n')
    if docs in ("Docs", "Scribe", "uppercase"):
        name = "Docs" if docs == "uppercase" else docs
        agent = "DOCS" if docs == "uppercase" else "docs"
        manifest += f'[[assistants]]\nname = "{name}"\nagent = "{agent}"\n'
    elif docs == "role-only":
        manifest += '[seats]\ndocs = "Docs"\n[[assistants]]\nname = "Docs"\nrole = "docs"\nagent = "spec-guard"\n'
    (team / "team.toml").write_text(manifest)

    def git(directory, *args):
        return subprocess.run(["git", *args], cwd=directory, env=env, check=True,
                              capture_output=True, text=True).stdout.strip()

    git(repo, "init", "-q")
    for name in ("docs/reference/SPEC.md", "zone/docs/INTERFACE.md", "zone/docs/SPEC.md", "README.md", "docs/design/SPEC-x.md",
                 "SPEC.md", "zone/docs/x.py"):
        target = repo / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("base\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "base")
    base = git(repo, "rev-parse", "HEAD")
    git(repo, "worktree", "add", "--detach", str(folder), base)
    git_dir = Path(git(folder, "rev-parse", "--absolute-git-dir"))
    (git_dir / "wuji-folder.json").write_text(json.dumps({"kind": kind, "zone": "Widget", "base": base}))
    target = folder / path
    if command == "git-add":
        target.write_text("changed\n")
        tool_input = {"command": f"git add {shlex.quote(path)}"}
    elif command == "tee":
        tool_input = {"command": f"tee {shlex.quote(str(target))}"}
    elif tool == "Bash":
        tool_input = {"command": command}
    else:
        tool_input = {"file_path": str(target)}
    payload = {"tool_name": tool, "tool_input": tool_input, "cwd": str(folder)}
    result = subprocess.run([sys.executable, str(HOOK), "pretool"], input=json.dumps(payload),
                            text=True, capture_output=True, env=env, cwd=folder, check=False)
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == expected
    if expected == 0:
        assert result.stderr == ""
    else:
        if tool != "Bash" or command in ("git-add", "tee"):
            assert (path if command == "git-add" else str(target)) in result.stderr
        if not workshop:
            assert "docs seat" in result.stderr.lower()
            assert len(result.stderr.splitlines()) == 1
