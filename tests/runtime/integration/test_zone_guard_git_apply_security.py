# codechi:test rit
from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES
import json
import os
from pathlib import Path
import shlex
import subprocess

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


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


@pytest.mark.parametrize("session,command,name,expected,token", [
    *[
        pytest.param(seat, command, None, expected, token, id=f"sec-tilde-{seat.lower()}-{form}")
        for seat in ("Kong", "Docs")
        for form, command, expected, token in (
            ("stdin-double", 'git apply < "~/p.diff"', 2, "cannot read the diff"),
            ("stdin-single", "git apply < '~/p.diff'", 2, "cannot read the diff"),
            ("stdin-unquoted", "git apply < ~/p.diff", 0, ""),
            ("cd-double", 'cd "~/x" && git apply x.diff', 2, "unknown folder"),
            ("env-c", 'env -C "~/x" git apply x.diff', 2, "unknown folder"),
            ("cd-unquoted", "cd ~/x && git apply x.diff", 0, ""),
            ("env-c-unquoted", "env -C ~/x git apply x.diff", 0, ""),
            ("env-c-attached", "env -C~/x git apply x.diff; ls ~/x", 2, "SPEC.md"),
            ("env-chdir-attached", "env --chdir=~/x git apply x.diff; ls ~/x", 2, "SPEC.md"),
            ("sudo-d-attached", "sudo -D~/x git apply x.diff; ls ~/x", 2, "SPEC.md"),
            ("sudo-chdir-attached", "sudo --chdir=~/x git apply x.diff; ls ~/x", 2, "SPEC.md"),
            ("pipe-double", 'cat "~/p.diff" | git apply', 2, "reading a pipe"),
            ("pipe-single", "cat '~/p.diff' | git apply", 2, "reading a pipe"),
            ("pipe-unquoted", "cat ~/p.diff | git apply", 0, ""),
        )
        if seat == "Kong" or not form.endswith("-attached")
    ],
    pytest.param("Kong", "env -C~/z env -C ~/y git apply x.diff", None, 2, "SPEC.md", id="sec-tilde-kong-chained-env"),
    pytest.param("Kong", "env -C~/z sudo -D ~/y git apply x.diff", None, 2, "SPEC.md", id="sec-tilde-kong-chained-sudo"),
    *[
        pytest.param(seat, command, None, 2, "`!` alias", id=f"r4-1-{seat.lower()}-{form}")
        for seat in ("Kong", "Docs")
        for form, command in (
            ("env-count-shell-alias", "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=alias.zap GIT_CONFIG_VALUE_0='!echo hi' git zap"),
            ("env-parameters-shell-alias", 'GIT_CONFIG_PARAMETERS="\'alias.zap=!echo hi\'" git zap'),
            ("parameters-over-count", 'GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=alias.zap GIT_CONFIG_VALUE_0=status GIT_CONFIG_PARAMETERS="\'alias.zap=!echo hi\'" git zap'),
        )
    ],
    *[
        pytest.param(seat, "git zap", "config-shell", 2, "`!` alias", id=f"r4-1b-{seat.lower()}-config-shell-alias")
        for seat in ("Kong", "Docs")
    ],
    pytest.param("Kong", "git -c alias.zap=apply zap", "/tmp/x/README.md", 2, "cannot read the diff", id="kong-alias"),
    pytest.param("Kong", "git -c alias.a=b -c alias.b=apply a", "/tmp/x/README.md", 2, "cannot read the diff", id="kong-alias-chain"),
    pytest.param("Kong", "V=apply git --config-env alias.zap=V zap", "/tmp/x/README.md", 2, "cannot read the diff", id="kong-alias-config-env"),
    pytest.param("Kong", "git -c alias.zap='apply -p0' zap", "/tmp/x/README.md", 2, "cannot read the diff", id="kong-alias-strip"),
    pytest.param("Kong", "git apply -C README.md", "/tmp/x/README.md", 2, "cannot read the diff", id="kong-context-value"),
    pytest.param("Kong", "git apply --exclude README.md", "/tmp/x/README.md", 2, "cannot read the diff", id="kong-exclude-value"),
    pytest.param("Kong", "git apply --include README.md", "/tmp/x/README.md", 2, "cannot read the diff", id="kong-include-value"),
    pytest.param("Kong", "git apply --whitespace README.md", "/tmp/x/README.md", 2, "cannot read the diff", id="kong-whitespace-value"),
    pytest.param("Kong", "git apply --build-fake-ancestor README.md", "/tmp/x/README.md", 2, "cannot read the diff", id="kong-ancestor-value"),
    pytest.param("Kong", "git apply", "b/$HOME/x", 2, "a name holding", id="kong-dollar-name"),
    pytest.param("Kong", "git -c alias.zap=status -c include.path={config} zap change.diff", "include-apply", 2, "include.path", id="kong-include-file-apply"),
    pytest.param("Docs", "git -c alias.zap=status -c include.path={config} zap change.diff", "include-apply", 2, "include.path", id="docs-include-file-apply"),
    pytest.param("Kong", "git lg", "config-log", 0, "", id="kong-no-stdin-config-log"),
    pytest.param("Orchestrator", "git apply change.diff", "file-config-apply", 2, "a name holding", id="orc-plain-apply-dollar-name"),
    pytest.param("Orchestrator", "git zap change.diff", "file-config-apply", 2, "a name holding", id="orc-config-file-apply"),
    pytest.param("Orchestrator", "git lg", "config-log", 0, "", id="orc-no-stdin-config-log"),
    pytest.param("Orchestrator", "git -c alias.zap=status -c include.path={config} zap change.diff", "include-apply", 2, "a name holding", id="orc-include-file-apply"),
    pytest.param("Orchestrator", "git -c alias.zap=status -c alias.a='-c include.path={config} zap' a change.diff", "include-apply", 2, "a name holding", id="orc-expansion-include-apply"),
    pytest.param("Kong", "git apply", "/tmp/$X/y", 2, "a name holding", id="kong-absolute-dollar-name"),
    pytest.param("Kong", "git apply", "b/../$X", 2, "a name holding", id="kong-climbing-dollar-name"),
    pytest.param("Kong", "git apply", "b/`id`/x", 2, "a name holding", id="kong-backtick-name"),
    pytest.param("Kong", "git apply", "b/x\0y", 2, "holding a NUL byte", id="kong-nul-name"),
    pytest.param("Kong", "echo patch | git -c alias.zap='!git apply' zap", None, 2, "a `!` alias the guard cannot follow", id="kong-pipe-shell-alias"),
    pytest.param("Kong", "echo patch | git --config-env=alias.zap=V zap", None, 2, "`--config-env=alias.zap=V`, an alias the guard cannot read", id="kong-pipe-unset-config-env"),
    pytest.param("Kong", "echo patch | git zap", None, 2, "an alias from git config the guard cannot read", id="kong-pipe-config-unknown"),
    pytest.param("Kong", "echo patch | git -c alias.b=status --config-env=alias.b=V b", None, 2, "`--config-env=alias.b=V`, an alias the guard cannot read", id="kong-pipe-shadowed-config-env"),
    pytest.param("Kong", "echo patch | git -c alias.b=status -c alias.a='--config-env=alias.b=V b' a", None, 2, "`--config-env=alias.b=V`, an alias the guard cannot read", id="kong-pipe-expansion-config-env"),
    pytest.param("Docs", "echo patch | git -c alias.zap='!git apply' zap", None, 2, "a `!` alias the guard cannot follow", id="docs-pipe-shell-alias"),
    pytest.param("Docs", "echo patch | git --config-env=alias.zap=V zap", None, 2, "`--config-env=alias.zap=V`, an alias the guard cannot read", id="docs-pipe-unset-config-env"),
    pytest.param("Docs", "echo patch | git zap", None, 2, "an alias from git config the guard cannot read", id="docs-pipe-config-unknown"),
    pytest.param("Kong", "echo patch | git -c alias.zap=status --config-env=include.path=V zap", None, 2, "include.path", id="kong-pipe-shadowed-include-config-env"),
    pytest.param("Docs", "echo patch | git -c alias.zap=status --config-env=include.path=V zap", None, 2, "include.path", id="docs-pipe-shadowed-include-config-env"),
    pytest.param("Kong", "echo patch | git -c alias.zap=status -c include.path=f zap", None, 2, "include.path", id="kong-pipe-literal-include"),
    pytest.param("Kong", "echo patch | git -c alias.zap=status -c Include.Path=f zap", None, 2, "Include.Path", id="kong-pipe-literal-include-case"),
    pytest.param("Docs", "echo patch | V=f git -c alias.zap=status --config-env=include.path=V zap", None, 2, "include.path", id="docs-pipe-prefix-set-include"),
    pytest.param("Kong", "echo patch | git -c alias.b=status -c alias.zap='-c include.path=f b' zap", None, 2, "include.path", id="kong-pipe-expansion-literal-include"),
    pytest.param("Widget", "echo patch | git -c alias.zap=status -c include.path=f zap", None, 2, "include.path", id="widget-pipe-literal-include"),
    pytest.param("Kong", "git -c alias.zap=status --config-env=include.path=V zap", None, 2, "include.path", id="kong-no-stdin-include-config-env"),
    pytest.param("Docs", "git -c alias.zap=status --config-env=include.path=V zap", None, 2, "include.path", id="docs-no-stdin-include-config-env"),
    pytest.param("Kong", "git -c include.path=f status", None, 2, "include.path", id="kong-no-stdin-literal-include"),
    pytest.param("Docs", "git -c include.path=f status", None, 2, "include.path", id="docs-no-stdin-literal-include"),
    pytest.param("Kong", "git -c alias.b=status -c alias.zap='-c include.path=f b' zap", None, 2, "include.path", id="kong-no-stdin-expansion-literal-include"),
    pytest.param("Kong", 'frob "git -c include.path=f status"', None, 2, "include.path", id="kong-runner-literal-include"),
    pytest.param("Kong", 'frob "git apply" < change.diff', "b/docs/design/SPEC.md", 2, "SPEC.md",
                 id="kong-runner-stdin-workshop-patch"),
    pytest.param("Kong", 'frob "git apply ./~/p.diff"', "b/docs/design/SPEC.md", 2, "SPEC.md",
                 id="kong-runner-file-workshop-patch-tilde"),
    pytest.param("Kong", 'frob "git apply change.diff"', "b/docs/design/SPEC.md", 2, "SPEC.md",
                 id="kong-runner-file-workshop-patch"),
    pytest.param("Kong", 'frob "git apply change.diff"', "b/README.md", 0, "",
                 id="kong-runner-file-in-walls-patch"),
    pytest.param("Kong", 'frob "git -c alias.zap=apply zap change.diff"', "b/docs/design/SPEC.md", 2, "SPEC.md",
                 id="kong-runner-alias-workshop-patch"),
    pytest.param("Kong", 'frob "git -c alias.zap=status zap change.diff"', "b/docs/design/SPEC.md", 0, "",
                 id="kong-runner-alias-status"),
    pytest.param("Kong", 'frob "git apply missing.diff"', None, 2, "the guard cannot read the diff",
                 id="kong-runner-missing-patch"),
    pytest.param("Kong", 'frob "git apply"', None, 2, "the guard cannot read the diff", id="kong-runner-bare-apply"),
    pytest.param("Kong", 'frob "git status"', "b/docs/design/SPEC.md", 0, "", id="kong-runner-status"),
    pytest.param("Kong", 'frob "git status" < change.diff', "b/docs/design/SPEC.md", 0, "",
                 id="kong-runner-stdin-status"),
    pytest.param("Kong", "git apply < change.diff", "b/docs/design/SPEC.md", 2, "SPEC.md",
                 id="kong-top-level-stdin-workshop-patch"),
    pytest.param("Kong", 'echo patch | frob "git apply"', None, 2,
                 "git apply or git am reading a pipe the guard cannot read", id="kong-runner-pipe-apply"),
    pytest.param("Kong", "git am -p1 < change.diff", "b/docs/design/SPEC.md", 2, "SPEC.md",
                 id="kong-top-level-stdin-workshop-am"),
    pytest.param("Kong", "git am -p1 change.diff", "b/docs/design/SPEC.md", 2, "SPEC.md",
                 id="kong-top-level-file-workshop-am"),
    pytest.param("Kong", 'frob "git am change.diff"', "b/docs/design/SPEC.md", 2, "SPEC.md",
                 id="kong-runner-file-workshop-am"),
    pytest.param("Designer-Dan", "git -c include.path=f status", None, 0, "", id="designer-no-stdin-literal-include"),
    pytest.param("Widget", "git -c include.path=f status", None, 0, "", id="widget-no-stdin-literal-include"),
    pytest.param("Designer-Dan", "echo patch | git -c alias.zap=status --config-env=include.path=V zap", None, 0, "", id="designer-pipe-include-config-env"),
    pytest.param("Widget", "echo patch | git -c alias.zap='!git apply' zap", None, 2, "a `!` alias the guard cannot follow", id="widget-pipe-shell-alias"),
    pytest.param("Widget", 'echo patch | frob "git -c alias.zap=\'!git apply\' zap"', None, 2, "`!` alias",
                 id="widget-runner-pipe-shell-alias"),
    pytest.param("Widget", 'echo x | frob "git status"', None, 0, "", id="widget-runner-pipe-status"),
    pytest.param("Widget", "echo patch | git --config-env=alias.zap=V zap", None, 2, "`--config-env=alias.zap=V`, an alias the guard cannot read", id="widget-pipe-unset-config-env"),
    pytest.param("Widget", "echo patch | git zap", "config-apply", 2, "git apply or git am reading a pipe the guard cannot read", id="widget-pipe-config-apply"),
    pytest.param("Kong", "echo evil.diff | xargs git zap", "config-apply", 2, "the guard cannot read the diff", id="kong-xargs-config-apply"),
    pytest.param("Kong", "git -c alias.zap='!git apply' zap", None, 2, "a `!` alias the guard cannot follow", id="kong-no-stdin-shell-alias"),
    pytest.param("Kong", "git --config-env=alias.zap=V zap", None, 0, "", id="kong-no-stdin-unset-config-env"),
    pytest.param("Kong", "git zap", None, 0, "", id="kong-no-stdin-config-unknown"),
    pytest.param("Docs", "git -c alias.zap='!git apply' zap", None, 2, "a `!` alias the guard cannot follow", id="docs-no-stdin-shell-alias"),
    pytest.param("Docs", "git --config-env=alias.zap=V zap", None, 0, "", id="docs-no-stdin-unset-config-env"),
    pytest.param("Docs", "git zap", None, 0, "", id="docs-no-stdin-config-unknown"),
    pytest.param("Widget", "git zap", None, 0, "", id="widget-no-stdin-unknown"),
    pytest.param("Widget", "echo patch | git lg", "config-log", 0, "", id="widget-pipe-config-log"),
    pytest.param("Kong", "echo patch | git -c alias.a=b -c alias.b=status a", None, 0, "", id="kong-pipe-readable-status"),
    pytest.param("Docs", "echo patch | git -c alias.a=b -c alias.b=status a", None, 0, "", id="docs-pipe-readable-status"),
    pytest.param("Widget", "echo patch | git -c alias.a=b -c alias.b=status a", None, 0, "", id="widget-pipe-readable-status"),
    pytest.param("Designer-Dan", "echo patch | git -c alias.zap='!git apply' zap", None, 0, "", id="designer-pipe-shell-alias"),
    pytest.param("Designer-Dan", "echo patch | git --config-env=alias.zap=V zap", None, 0, "", id="designer-pipe-unset-config-env"),
    pytest.param("Designer-Dan", "echo patch | git zap", None, 0, "", id="designer-pipe-config-unknown"),
    *[
        pytest.param(seat, command, None, 2, token, id=f"r4r-R4-{seat.lower()}-{form}")
        for seat in ("Kong", "Docs")
        for form, command, token in (
            ("count", "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=alias.zap GIT_CONFIG_VALUE_0='!echo $HOME' git zap", "GIT_CONFIG_VALUE_0"),
            ("parameters", "GIT_CONFIG_PARAMETERS=\"'alias.zap=!echo \\$HOME'\" git zap", "GIT_CONFIG_PARAMETERS"),
            ("config-env", "V='!echo $HOME' git --config-env=alias.zap=V zap", "--config-env=alias.zap=V"),
        )
    ],
])
def test_kong_git_apply_security(tmp_path, run_hook, session, command, name, expected, token):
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
    if name and name.startswith("config-"):
        alias, target = {"config-apply": ("zap", "apply"), "config-log": ("lg", "log"),
                         "config-shell": ("zap", "!echo hi")}[name]
        config = home / ".gitconfig"
        config.write_text(f"[alias]\n{alias} = {target}\n")
        env["GIT_CONFIG_GLOBAL"] = str(config)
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
    result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env, cwd=cwd)
    assert result.returncode == expected, result.stderr
    if expected:
        assert token in result.stderr
        if token == "a name holding":
            assert "write the path out with no $ or backtick" in result.stderr
    else:
        assert result.stderr == ""
