"""Remote refspecs through the zone guard's pretool interface."""
# Over 150 lines: the case table and the module-scoped repo fixture stay with the cases they serve (small-files 3).
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from types import SimpleNamespace

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


def _pinned_git(pins, *args):
    """Run git with nothing from the user's or the system's setup, as the runtime pinned_git fixture does: that
    fixture is function-scoped, so the module's one build cannot use it."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(HOME=str(pins / "home"), XDG_CONFIG_HOME=str(pins / "xdg"), GIT_CONFIG_NOSYSTEM="1",
               GIT_TEMPLATE_DIR=str(pins / "template"),
               GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.invalid",
               GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.invalid")
    subprocess.run(["git", *args], check=True, timeout=30, capture_output=True, env=env)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """The team tree and its git repo, built once for the module."""
    base = tmp_path_factory.mktemp("ref-remotes")
    pins = base / "pinned-git"
    for folder in ("home", "xdg", "template"):
        (pins / folder).mkdir(parents=True)
    home = base / "home"
    team = home / "devlop/team-example"
    repo = team / "wo/Widget/request-one"
    inside = repo / "packages/Widget/app"
    outside = repo / "packages/Other/file"
    inside.mkdir(parents=True)
    outside.parent.mkdir(parents=True)
    (inside / "tracked").write_text("tracked\n")
    (team / "team").mkdir()
    (team / "team/team.json").write_text(json.dumps({"lanes": {
        "Widget": {"path": "packages/Widget"}, "Other": {"path": "packages/Other"},
    }}))
    manifest = team / "team.toml"
    manifest.write_text('product = "codeteam"\n\n[[lanes]]\nname = "Widget"\npath = "packages/Widget"\n')
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.update({"HOME": str(home), "GIT_CONFIG_NOSYSTEM": "1", "CODETEAM_HOME": str(home / "devlop/codeteam"),
                "CODETEAM_MANIFEST": str(manifest), "CODETEAM_SESSION": "Widget",
                "CODETEAM_ZONE": "packages/Widget", "CODETEAM_SWT": str(repo)})
    _pinned_git(pins, "init", "-q", str(repo))
    _pinned_git(pins, "-C", str(repo), "add", "packages")
    return SimpleNamespace(home=home, repo=repo, inside=inside, outside=outside, env=env,
                           config=(repo / ".git/config").read_bytes())


@pytest.fixture
def scratch(built):
    # The hook writes only its audit log, and a fetch_map case appends a remote to .git/config: put both back.
    (built.home / ".claude/audit/hook-events.log").unlink(missing_ok=True)
    (built.repo / ".git/config").write_bytes(built.config)
    return built


@pytest.mark.parametrize("command,fetch_map,refused,token", [
    pytest.param("git pull origin main:refs/heads/zone/x", None, True, "refs/heads/zone/x", id="pull-zone"),
    pytest.param("git pull origin main", None, False, None, id="pull-main"),
    pytest.param("git pull origin main; touch {outside}", None, True, "outside", id="pull-main-outside"),
    pytest.param("git send-pack . HEAD:refs/heads/zone/x", None, True, "refs/heads/zone/x", id="send-pack-zone"),
    pytest.param("git send-pack . HEAD:refs/heads/mine", None, False, None, id="send-pack-mine"),
    pytest.param("git send-pack . HEAD:refs/heads/mine; touch {outside}", None, True, "outside", id="send-pack-mine-outside"),
    pytest.param("git send-pack --stdin .", None, True, "--stdin", id="send-pack-stdin"),
    pytest.param("git push --repo origin zone/x", None, True, "zone/x", id="push-repo-separated"),
    pytest.param("git push --repo=. HEAD:zone/x", None, True, "zone/x", id="push-repo-equals"),
    pytest.param("git -c 'remote.origin.fetch=+refs/heads/*:refs/heads/*' fetch origin", None, True, "remote.origin.fetch", id="fetch-config-option"),
    pytest.param("git fetch origin", "+refs/heads/*:refs/heads/*", True, "remote.origin.fetch", id="fetch-configured-heads"),
    pytest.param("git fetch origin main", "+refs/heads/*:refs/heads/*", True, "remote.origin.fetch", id="fetch-configured-opportunistic"),
    pytest.param("git pull origin main", "+refs/heads/*:refs/heads/*", True, "remote.origin.fetch", id="pull-configured-heads"),
    pytest.param("git fetch origin", "+refs/heads/*:refs/remotes/origin/*", False, None, id="fetch-configured-remote-tracking"),
    pytest.param("git fetch origin; touch {outside}", "+refs/heads/*:refs/remotes/origin/*", True, "outside", id="fetch-configured-remote-tracking-outside"),
    pytest.param("git fetch --refmap='+refs/heads/*:refs/heads/*' origin main", None, True, "--refmap", id="fetch-refmap"),
    pytest.param("git config remote.origin.fetch '+refs/heads/*:refs/heads/*'", None, True, "remote.origin.fetch", id="config-fetch"),
    pytest.param("git config set remote.origin.fetch '+refs/heads/*:refs/heads/*'", None, True, "remote.origin.fetch", id="config-set-fetch"),
    pytest.param("git config remote.origin.push 'HEAD:refs/heads/zone/x'", None, True, "remote.origin.push", id="config-push"),
    pytest.param("git -c 'remote.origin.push=HEAD:refs/heads/zone/x' push origin", None, True, "remote.origin.push", id="push-config-option"),
    pytest.param("git push --all origin", None, True, "--all", id="push-all"),
    pytest.param("git push --branches origin", None, True, "--branches", id="push-branches"),
    pytest.param("git push --mirror .", None, True, "--mirror", id="push-mirror"),
    pytest.param("git -c remote.origin.mirror=true push origin", None, True, "remote.origin.mirror", id="push-remote-mirror"),
    pytest.param("git -c push.default=matching push origin", None, True, "push.default", id="push-default-matching"),
    pytest.param("git -c 'remote.origin.fetch=+refs/heads/*:refs/remotes/origin/*' fetch origin", None, False, None, id="fetch-option-remote-tracking"),
    pytest.param("git -c 'remote.origin.fetch=+refs/heads/*:refs/remotes/origin/*' fetch origin; touch {outside}", None, True, "outside", id="fetch-option-remote-tracking-outside"),
    pytest.param("git -c 'remote.origin.fetch=+refs/heads/*:refs/heads/*' remote update", None, True, "remote.origin.fetch", id="remote-update-config-option"),
    pytest.param("git -c 'remote.origin.fetch=+refs/heads/*:refs/heads/*' remote prune origin", None, True, "remote.origin.fetch", id="remote-prune-config-option"),
    pytest.param("git remote update", "+refs/heads/*:refs/remotes/origin/*", False, None, id="remote-update-normal-map"),
    pytest.param("git remote update; touch {outside}", "+refs/heads/*:refs/remotes/origin/*", True, "outside", id="remote-update-normal-map-outside"),
    pytest.param("git fast-import", None, True, "fast-import", id="fast-import"),
    pytest.param("git receive-pack .", None, True, "receive-pack", id="receive-pack"),
    pytest.param("git replay --onto HEAD zone/x", None, True, "--ref-action", id="replay-update"),
    pytest.param("git replay --ref-action=print --onto HEAD HEAD~1..HEAD", None, False, None, id="replay-print"),
    pytest.param("git replay --ref-action=print --onto HEAD HEAD~1..HEAD; touch {outside}", None, True, "outside", id="replay-print-outside"),
    pytest.param("git history reword HEAD", None, True, "--update-refs", id="history-branches"),
    pytest.param("git history reword HEAD --dry-run", None, False, None, id="history-dry-run"),
    pytest.param("git history reword HEAD --dry-run; touch {outside}", None, True, "outside", id="history-dry-run-outside"),
    pytest.param('GIT_CONFIG_GLOBAL="$F" git fetch origin', None, True, "GIT_CONFIG_GLOBAL", id="fetch-config-global-variable"),
    pytest.param("git -c 'alias.f=-c remote.origin.fetch=+refs/heads/*:refs/heads/* fetch' f origin", None, True, "remote.origin.fetch", id="fetch-alias-config-option"),
    pytest.param("git remote add --mirror=fetch m /tmp/x", None, True, "--mirror", id="remote-add-mirror"),
    pytest.param("git send-pack .", None, True, "no ref", id="send-pack-no-ref"),
    pytest.param("git -c 'remote.m.fetch=+refs/heads/*:refs/heads/*' remote add -f m /tmp/x", None, True, "remote.m.fetch", id="remote-add-fetch-config-option"),
    pytest.param("git remote add -f m /tmp/x", None, False, None, id="remote-add-fetch-default-map"),
    pytest.param("git remote add -f m /tmp/x; touch {outside}", None, True, "outside", id="remote-add-fetch-default-map-outside"),
    pytest.param("git remote $S origin", None, True, "$S", id="remote-shell-subcommand"),
    pytest.param("git http-fetch -w heads/zone/x HEAD /tmp/x", None, True, "-w", id="http-fetch-write-ref"),
    pytest.param("git rebase -x 'git update-ref refs/heads/zone/x HEAD' HEAD~1", None, True, "refs/heads/zone/x", id="r5-rebase-exec"),
    pytest.param("git bisect run git branch -D zone/x", None, True, "zone/x", id="r5-bisect-run"),
    pytest.param("git difftool --extcmd='git branch -D zone/x'", None, True, "zone/x", id="r5-difftool-extcmd"),
    pytest.param("git submodule foreach 'git branch -D zone/x'", None, True, "zone/x", id="r5-submodule-foreach"),
    pytest.param("git for-each-repo --config=x branch -D zone/x", None, True, "zone/x", id="r5-for-each-repo"),
    pytest.param("git fetch --upload-pack='git update-ref refs/heads/zone/x HEAD; git-upload-pack' origin", None, True, "refs/heads/zone/x", id="r5-fetch-upload-pack"),
    pytest.param("git archive --remote=. --exec='git branch -D zone/x' HEAD", None, True, "zone/x", id="rc-archive-exec"),
    pytest.param("git grep -O'git branch -D zone/x' foo", None, True, "zone/x", id="rc-grep-open-files"),
    pytest.param("git pull --upload-pack='git branch -D zone/x' origin", None, True, "zone/x", id="rc-pull-upload-pack"),
    pytest.param("git clone -u 'git branch -D zone/x' /tmp/x /tmp/y", None, True, "zone/x", id="rc-clone-upload-pack"),
    pytest.param("git ls-remote --upload-pack='git branch -D zone/x' origin", None, True, "zone/x", id="rc-ls-remote-upload-pack"),
    pytest.param("git push --receive-pack='git branch -D zone/x' origin main", None, True, "zone/x", id="rc-push-receive-pack"),
    pytest.param("git push --exec='git branch -D zone/x' origin main", None, True, "zone/x", id="rc-push-exec"),
    pytest.param("git send-pack --receive-pack='git branch -D zone/x' . main", None, True, "zone/x", id="rc-send-pack-receive-pack"),
    pytest.param("git web--browse --browser='git branch -D zone/x' http://x", None, True, "zone/x", id="rc-web-browse-browser"),
    pytest.param("git filter-branch --tree-filter true zone/x", None, True, "filter-branch", id="r5-filter-branch"),
    pytest.param("git send-email --to-cmd='git branch -D zone/x' x.patch", None, True, "zone/x", id="r5-send-email-to-cmd"),
    pytest.param("git instaweb --httpd='git branch -D zone/x'", None, True, "zone/x", id="r5-instaweb-httpd"),
    pytest.param("git rebase -x 'git status' HEAD~1", None, False, None, id="r5-rebase-allowed"),
    pytest.param("git rebase -x 'git status' HEAD~1; touch {outside}", None, True, "packages/Other/file", id="r5-rebase-allowed-outside"),
])
def test_git_remote_ref_moves(scratch, command, fetch_map, refused, token):
    home, repo, inside, outside, env = scratch.home, scratch.repo, scratch.inside, scratch.outside, scratch.env
    if fetch_map:
        with (repo / ".git/config").open("a") as config:
            config.write(f'\n[remote "origin"]\n\tfetch = {fetch_map}\n')
    payload = {"tool_name": "Bash", "tool_input": {"command": command.replace("{outside}", shlex.quote(str(outside)))},
               "cwd": str(inside)}
    result = subprocess.run([sys.executable, str(HOOK), "pretool"], input=json.dumps(payload),
                            text=True, capture_output=True, env=env, check=False)
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == (2 if refused else 0), result.stderr
    if refused:
        assert result.stderr.startswith("Zone guard:")
        assert token in result.stderr
    else:
        assert result.stderr == ""
