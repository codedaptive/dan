# codechi:test rit
import shlex

import pytest


@pytest.mark.parametrize("command,name,token", [
    pytest.param("git -c alias.zap=apply zap", "b/../../BKit/app/x", "cannot read the diff", id="lane-alias"),
    pytest.param("git -c alias.a=b -c alias.b=apply a", "b/../../BKit/app/x", "cannot read the diff", id="lane-alias-chain"),
    pytest.param("V=apply git --config-env alias.zap=V zap", "b/../../BKit/app/x", "cannot read the diff", id="lane-alias-config-env"),
    pytest.param("git -c alias.zap='apply -p0' zap", "../../BKit/app/x", "cannot read the diff", id="lane-alias-strip"),
    pytest.param(" ".join(["git", *(f"-c alias.a{n}=a{n + 1}" for n in range(1, 6)), "-c alias.a6=apply a1"]),
                 "b/../../BKit/app/x", "cannot read the diff", id="lane-alias-six-deep"),
    pytest.param("git apply -C README.md", "b/../../BKit/app/x", "cannot read the diff", id="lane-context-value"),
    pytest.param("git apply --exclude README.md", "b/../../BKit/app/x", "cannot read the diff", id="lane-exclude-value"),
    pytest.param("git apply --include README.md", "b/../../BKit/app/x", "cannot read the diff", id="lane-include-value"),
    pytest.param("git apply --whitespace README.md", "b/../../BKit/app/x", "cannot read the diff", id="lane-whitespace-value"),
    pytest.param("git apply --build-fake-ancestor README.md", "b/../../BKit/app/x", "cannot read the diff", id="lane-ancestor-value"),
    pytest.param("echo patch | git -c alias.zap='!git apply' zap", None, "a `!` alias the guard cannot follow", id="lane-pipe-shell-alias"),
    pytest.param("echo patch | git --config-env=alias.zap=V zap", None, "`--config-env=alias.zap=V`, an alias the guard cannot read", id="lane-pipe-unset-config-env"),
    pytest.param("echo patch | git zap", "config-apply", "git apply or git am reading a pipe the guard cannot read", id="lane-pipe-config-apply"),
    pytest.param("git zap", None, "", id="lane-no-stdin-unknown"),
    pytest.param("echo patch | git lg", "config-log", "", id="lane-pipe-config-log"),
    pytest.param("echo patch | git -c alias.a=b -c alias.b=status a", None, "", id="lane-pipe-readable-status"),
    pytest.param("git zap {diff}", "file-apply", "BKit", id="lane-config-file-apply"),
    pytest.param("frob git apply {diff}", "file-apply", "BKit", id="lane-runner-file-apply"),
    pytest.param("git am {diff}", "am-file", "packages/kits/BKit/app/x", id="lane-am-worktree-top"),
    pytest.param("git -c alias.zap=status -c include.path={config} zap {diff}", "file-include-apply", "BKit", id="lane-include-file-apply"),
    pytest.param("GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=alias.q GIT_CONFIG_VALUE_0='$HOME' git zap {diff}", "file-apply", "the guard cannot read the alias", id="lane-unknown-env-config-file-apply"),
    pytest.param("git -c alias.zap=status -c alias.a='-c include.path={config} zap' a {diff}", "file-include-apply", "BKit", id="lane-expansion-include-apply"),
    pytest.param("git -C '$X' zap {diff}", "file-apply", "the guard cannot read the alias", id="lane-unplaced-c-config-file-apply"),
    pytest.param("git lg", "config-log", "", id="lane-no-stdin-config-log"),
    pytest.param("git status", None, "", id="lane-status"),
    pytest.param("git log", None, "", id="lane-log"),
])
def test_lane_git_apply_security(guard, monkeypatch, command, name, token):
    monkeypatch.delenv("V", raising=False)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    (guard.a / "README.md").write_text("not a diff\n")
    if name == "am-file":
        (guard.a.parents[3] / ".git").mkdir()
        diff = guard.home / "change.mbox"
        diff.write_text("From 0123456789012345678901234567890123456789 Mon Sep 17 00:00:00 2001\n"
                        "From: Test <test@example.invalid>\nSubject: [PATCH] change\n\n---\n"
                        "diff --git a/packages/kits/BKit/app/x b/packages/kits/BKit/app/x\n"
                        "--- a/packages/kits/BKit/app/x\n+++ b/packages/kits/BKit/app/x\n"
                        "@@ -1 +1 @@\n-old\n+new\n")
        command = command.format(diff=shlex.quote(str(diff)))
    elif name and name.startswith("config-"):
        alias, target = ("zap", "apply") if name == "config-apply" else ("lg", "log")
        (guard.home / ".gitconfig").write_text(f"[alias]\n{alias} = {target}\n")
    elif name and name.startswith("file-"):
        (guard.a / "~").mkdir()
        (guard.a / "~/x").symlink_to(guard.b, target_is_directory=True)
        diff = guard.home / "change.diff"
        diff.write_text("--- a/~/x/y\n+++ b/~/x/y\n@@ -1 +1 @@\n-old\n+new\n")
        config = guard.home / ("inc/config" if name == "file-include-apply" else ".gitconfig")
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text("[alias]\nzap = apply\n")
        command = command.format(diff=shlex.quote(str(diff)), config=shlex.quote(str(config)))
    elif name:
        command += f" <<'EOF'\n--- {name}\n+++ {name}\n@@ -1 +1 @@\n-old\n+new\nEOF"
    decision = guard.decide("Bash", {"command": command}, str(guard.a))
    if token:
        assert decision is not None
        assert token in decision
    else:
        assert decision is None


@pytest.mark.parametrize("template,name,expected", [
    pytest.param("env -C ~+ git apply x.diff", "x", "the folder `~+`", id="sec-tilde-lane-env-c-plus"),
    pytest.param("env -C ~- git apply x.diff", "x", "the folder `~-`", id="sec-tilde-lane-env-c-minus"),
    pytest.param("sudo -D ~1 git apply x.diff", "x", "the folder `~1`", id="sec-tilde-lane-sudo-d-number"),
    pytest.param("cd ~- && git apply x.diff", "x", "the folder `~-`", id="sec-tilde-lane-cd-minus"),
    pytest.param("env GIT_WORK_TREE=~/x git apply {}", "x", "BKit", id="lane-env-work-tree-tilde"),
    pytest.param('git -C "~/x" apply {}', "x", "BKit", id="lane-c-double-quoted-tilde"),
    pytest.param("git -C '~/x' apply {}", "x", "BKit", id="lane-c-single-quoted-tilde"),
    pytest.param('git --work-tree "~/x" apply {}', "x", "BKit", id="lane-work-tree-quoted-tilde"),
    pytest.param('git apply --directory "~/x" {}', "x", "BKit", id="lane-directory-quoted-tilde"),
    pytest.param("git apply {}", "~/x/y", "BKit", id="lane-diff-name-tilde"),
    pytest.param('git apply --directory="~/x" {}', "x", "BKit", id="lane-directory-attached-tilde"),
    pytest.param("git -C ~/x apply {}", "x", None, id="lane-c-unquoted-tilde"),
    pytest.param('git apply < "~/p.diff"', "x", "cannot read the diff", id="sec-tilde-lane-stdin-double"),
    pytest.param("git apply < '~/p.diff'", "x", "cannot read the diff", id="sec-tilde-lane-stdin-single"),
    pytest.param("git apply < ~/p.diff", "x", None, id="sec-tilde-lane-stdin-unquoted"),
    pytest.param('cd "~/x" && git apply x.diff', "x", "the folder `~/x`", id="sec-tilde-lane-cd-double"),
    pytest.param("cd '~/x' && git apply x.diff", "x", "the folder `~/x`", id="sec-tilde-lane-cd-single"),
    pytest.param('pushd "~/x" && git apply x.diff', "x", "the folder `~/x`", id="sec-tilde-lane-pushd"),
    pytest.param('env -C "~/x" git apply x.diff', "x", "the folder `~/x`", id="sec-tilde-lane-env-c"),
    pytest.param("cd ~/x && git apply x.diff", "x", None, id="sec-tilde-lane-cd-unquoted"),
    pytest.param("env -C ~/x git apply x.diff", "x", None, id="sec-tilde-lane-env-c-unquoted"),
    pytest.param("env -C~/x git apply x.diff; ls ~/x", "x", "BKit", id="sec-tilde-lane-env-c-attached"),
    pytest.param("env --chdir=~/x git apply x.diff; ls ~/x", "x", "BKit", id="sec-tilde-lane-env-chdir-attached"),
    pytest.param("sudo -D~/x git apply x.diff; ls ~/x", "x", "BKit", id="sec-tilde-lane-sudo-d-attached"),
    pytest.param("sudo --chdir=~/x git apply x.diff; ls ~/x", "x", "BKit", id="sec-tilde-lane-sudo-chdir-attached"),
    pytest.param("env -C~/z env -C ~/y git apply x.diff", "x", "BKit", id="sec-tilde-lane-chained-env"),
    pytest.param("env -C~/z sudo -D ~/y git apply x.diff", "x", "BKit", id="sec-tilde-lane-chained-sudo"),
    pytest.param('cat "~/p.diff" | git apply', "x", "reading a pipe", id="sec-tilde-lane-pipe-double"),
    pytest.param("cat '~/p.diff' | git apply", "x", "reading a pipe", id="sec-tilde-lane-pipe-single"),
    pytest.param("cat ~/p.diff | git apply", "x", None, id="sec-tilde-lane-pipe-unquoted"),
])
def test_lane_git_apply_tilde(guard, template, name, expected):
    (guard.home / "x").symlink_to(guard.a, target_is_directory=True)
    (guard.a / "~").mkdir()
    (guard.a / "~/x").symlink_to(guard.b, target_is_directory=True)
    (guard.home / "y").symlink_to(guard.b, target_is_directory=True)
    (guard.a / "~/z/~/y").mkdir(parents=True)
    (guard.a / "~/z/~/y/x.diff").write_text("--- a/x\n+++ b/x\n@@ -1 +1 @@\n-old\n+new\n")
    diff = guard.home / "change.diff"
    diff.write_text(f"--- a/{name}\n+++ b/{name}\n@@ -1 +1 @@\n-old\n+new\n")
    (guard.home / "p.diff").write_text("--- a/x\n+++ b/x\n@@ -1 +1 @@\n-old\n+new\n")
    (guard.a / "x.diff").write_text("--- a/x\n+++ b/x\n@@ -1 +1 @@\n-old\n+new\n")
    (guard.b / "x.diff").write_text("--- a/x\n+++ b/x\n@@ -1 +1 @@\n-old\n+new\n")
    (guard.a / "~/p.diff").write_text("--- a/../../BKit/app/x\n+++ b/../../BKit/app/x\n@@ -1 +1 @@\n-old\n+new\n")
    command = template.format(shlex.quote(str(diff)))
    decision = guard.decide("Bash", {"command": command}, str(guard.a))
    if expected:
        assert decision is not None
        assert expected in decision
    else:
        assert decision is None
