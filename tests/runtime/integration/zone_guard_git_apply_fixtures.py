from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES
import json
import os
from pathlib import Path
import shlex
import subprocess


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


def judge_apply(tmp_path, run_hook, session, command, name, token):
    home = tmp_path.resolve() / "home"
    team = home / "devlop/team-example"
    repo = home / "devlop/main-repo"
    folder = team / "wo/Widget/request-one"
    outside = home / "outside"
    repo.mkdir(parents=True)
    folder.parent.mkdir(parents=True)
    outside.mkdir()
    (outside / "README.md").write_text("not a diff\n")
    (home / "x").mkdir()
    (home / "y").mkdir()
    (outside / "~/x").mkdir(parents=True)
    (outside / "~/z/~/y").mkdir(parents=True)
    (outside / "~/z/~/y/x.diff").write_text("--- a/x\n+++ b/x\n@@ -1 +1 @@\n-old\n+new\n")
    (home / "y/x.diff").write_text("--- a/../devlop/team-example/wo/Widget/request-one/docs/design/SPEC.md\n"
                                   "+++ b/../devlop/team-example/wo/Widget/request-one/docs/design/SPEC.md\n"
                                   "@@ -1 +1 @@\n-old\n+new\n")
    (home / "p.diff").write_text("--- a/x\n+++ b/x\n@@ -1 +1 @@\n-old\n+new\n")
    (home / "x/x.diff").write_text("--- a/x\n+++ b/x\n@@ -1 +1 @@\n-old\n+new\n")
    (outside / "~/p.diff").write_text(f"--- {folder}/docs/design/SPEC.md\n+++ {folder}/docs/design/SPEC.md\n@@ -1 +1 @@\n-old\n+new\n")
    climb = "../../../devlop/team-example/wo/Widget/request-one/docs/design/SPEC.md"
    (outside / "~/x/x.diff").write_text(f"--- a/{climb}\n+++ b/{climb}\n@@ -1 +1 @@\n-old\n+new\n")
    env = {k: v for k, v in os.environ.items() if not k.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.pop("V", None)
    env.update(HOME=str(home), **{env_name('CODETEAM_HOME'): str(home / "devlop/codeteam")},
               **{env_name('CODETEAM_MANIFEST'): str(team / "team.toml")}, **{env_name('CODETEAM_SESSION'): session},
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.invalid",
               GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.invalid")
    subprocess.run(["git", "init", "-q", str(repo)], env=env, check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "maintenance.auto=false", "commit", "-q", "--allow-empty", "-m", "base"],
                   env=env, check=True)
    subprocess.run(["git", "-C", str(repo), "worktree", "add", "-q", "--detach", str(folder)], env=env, check=True)
    (team / "team").mkdir()
    (team / "team/team.json").write_text(json.dumps({"lanes": {"Widget": {"path": "."}}}))
    (team / "team.toml").write_text(f"worktree_root = {json.dumps(str(team))}\nrepo = {json.dumps(str(repo))}\n"
                                    'workshop_files = ["docs/design/"]\n'
                                    '[[lanes]]\nname = "Widget"\npath = "."\n'
                                    '[[assistants]]\nname = "Kong"\nagent = "spec-guard"\n'
                                    '[[assistants]]\nname = "Docs"\nagent = "docs"\n'
                                    '[[assistants]]\nname = "Designer-Dan"\nrole = "designer"\nagent = "repo-designer"\n')
    if session == "Widget":
        env.update(**{env_name('CODETEAM_ZONE'): "."}, **{env_name('CODETEAM_SWT'): str(team / "workcrews/Widget/swt")})
    if name == "literal-tilde-alias":
        (outside / "~/x/.git").mkdir()
        (outside / "~/x/.git/config").write_text("[alias]\nzap = apply\n")
    elif name == "home-tilde-shell-alias":
        subprocess.run(["git", "init", "-q", str(home / "x")], env=env, check=True)
        subprocess.run(["git", "-C", str(home / "x"), "config", "alias.zap", "!echo hi"], env=env, check=True)
    elif name and name.startswith("config-"):
        alias, target = {"config-apply": ("zap", "apply"), "config-log": ("lg", "log"),
                         "config-shell": ("zap", "!echo hi"),
                         "config-include": ("zap", "-c include.path=f status")}[name]
        config = home / ".gitconfig"
        config.write_text(f"[alias]\n{alias} = {target}\n")
        env["GIT_CONFIG_GLOBAL"] = str(config)
    elif name == "runner-list":
        env.pop("GIT_CONFIG_GLOBAL")
        runner_folder = folder if session == "Widget" else outside
        (runner_folder / "list").write_text("change.diff\0" if "-0a" in command else "change.diff\n")
        (runner_folder / "change.diff").write_text("--- a/x\n+++ b/x\n@@ -1 +1 @@\n-old\n+new\n")
    elif name and name.startswith(("include-", "file-")):
        config = home / ("inc/config" if name.startswith("include-") else ".gitconfig")
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text("[alias]\nzap = apply\n")
        command = command.format(config=shlex.quote(str(config)))
        if name.startswith("file-"):
            env["GIT_CONFIG_GLOBAL"] = str(config)
        (outside / "change.diff").write_text("--- b/$HOME/x\n+++ b/$HOME/x\n@@ -1 +1 @@\n-old\n+new\n")
    elif name:
        diff = f"--- {name}\n+++ {name}\n@@ -1 +1 @@\n-old\n+new\n"
        if name in ("b/docs/design/SPEC.md", "b/README.md"):
            target = folder / name.removeprefix("b/")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("old\n")
            if "./~/p.diff" in command:
                (folder / "~").mkdir()
                (folder / "~/p.diff").write_text(diff)
            else:
                (folder / "change.diff").write_text(diff)
        elif token in ("a name holding", "holding a NUL byte"):
            (outside / "change.diff").write_text(diff)
            command += " change.diff"
        else:
            command += f" <<'EOF'\n{diff}EOF"
    cwd = folder if session == "Widget" or name in ("b/docs/design/SPEC.md", "b/README.md") else outside
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)}
    return run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env, cwd=cwd)
