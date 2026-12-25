import json
from datetime import datetime, timezone
from pathlib import Path
import shlex

import pytest

from test_zone_guard_ref_wrappers import scratch
from test_zone_guard_run_hook import run_hook


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("command,refused,token", [
    pytest.param("CARGO_TARGET_DIR={other} cargo test", True, "{other}", id="target-outside-live-lift"),
    pytest.param("cd {inside}; CARGO_TARGET_DIR={inside} cargo test", False, None, id="target-inside"),
    pytest.param("TMPDIR={other} cargo build", True, "{other}", id="tmpdir-outside"),
    pytest.param("cd {inside}; TMPDIR=/tmp/x cargo build", False, None, id="tmpdir-free"),
    pytest.param("export CARGO_TARGET_DIR={other}; cargo test", True, "{other}", id="export-target-outside"),
    pytest.param("cd {inside}; export PATH=$PATH:/opt/x; cargo test", False, None, id="export-path"),
    pytest.param("CARGO_TARGET_DIR={other}; cargo build", True, "{other}", id="assignment-target-outside"),
    pytest.param("export CARGO_TARGET_DIR={other}; export CARGO_TARGET_DIR={inside}; cargo build",
                 True, "{other}", id="export-target-rebound"),
    pytest.param("ZONE_TOOL=/opt/x/zone-tool make zone-test-one DIR=packages/Widget", False, None, id="make-tool"),
    pytest.param("ZONE_ROOT=/x make zone-test-one DIR=packages/Widget", False, None, id="make-root"),
    pytest.param("ZONE_ROOT={other} make zone-test-one DIR=packages/Widget",
                 True, "{other}", id="make-root-prefix-outside"),
    pytest.param("ZONE_ROOT={inside} make zone-test-one DIR=packages/Widget",
                 False, None, id="make-root-prefix-inside"),
    pytest.param("make zone-test-one DIR=packages/Widget ZONE_ROOT={other}",
                 True, "{other}", id="make-root-line-outside"),
    pytest.param("make zone-test-one DIR=packages/Widget ZONE_ROOT={inside}",
                 False, None, id="make-root-line-inside"),
    pytest.param("make zone-test-one DIR=packages/Widget 'ZONE_ROOT!=mktemp -d'",
                 False, None, id="make-root-line-shell-assign-mktemp"),
    pytest.param("make zone-test-one DIR=packages/Widget 'ZONE_ROOT!=mktemp -d -p {other}'",
                 True, "{other}/tmp.XXXXXXXXXX", id="make-root-line-shell-assign-mktemp-outside"),
    pytest.param("make zone-test-one DIR=packages/Widget ZONE_ROOT=",
                 True, "with an empty ZONE_ROOT=", id="make-root-line-empty"),
    pytest.param("make zone-test-one DIR=packages/Widget ZONE_ROOT:::={other}",
                 True, "`make zone-test-one` with ZONE_ROOT=", id="make-root-line-immediate-assign-outside"),
    pytest.param("make zone-test-one DIR=packages/Widget ZONE_ROOT::={other}",
                 True, "`make zone-test-one` with ZONE_ROOT=", id="make-root-line-posix-assign-outside"),
    pytest.param("make zone-test-one DIR=packages/Widget ZONE_ROOT::={inside}",
                 False, None, id="make-root-line-posix-assign-inside"),
    pytest.param("make zone-test-one DIR=packages/Widget ZONE_ROOT:::={inside}",
                 False, None, id="make-root-line-immediate-assign-inside"),
    pytest.param("make zone-test-one DIR=packages/Widget 'ZONE_ROOT!=printf {inside}'",
                 True, "`make zone-test-one` with ZONE_ROOT!=", id="make-root-line-shell-assign"),
    pytest.param("make zone-test-one DIR=packages/Widget ZONE_ROOT={other} ZONE_ROOT?={inside}",
                 True, "{other}", id="make-root-line-repeated"),
    pytest.param("ZONE_ROOT={other} MAKEFLAGS=e make zone-test-one DIR=packages/Widget",
                 True, "{other}", id="make-root-makeflags-outside"),
    pytest.param("MAKEFLAGS=ek ZONE_ROOT={inside} make zone-test-one DIR=packages/Widget",
                 False, None, id="make-root-makeflags-inside"),
    pytest.param("ZONE_ROOT=packages/Widget/t make zone-test-one DIR=packages/Widget",
                 False, None, id="make-root-relative-inside"),
    pytest.param("ZONE_ROOT=outside make zone-test-one DIR=packages/Widget",
                 True, "{repo}/outside", id="make-root-relative-outside"),
    pytest.param("cd {inside}; ZONE_ROOT=outside make -C ../.. zone-test-one DIR=packages/Widget",
                 True, "{repo}/outside", id="make-root-relative-dir-refused"),
    pytest.param("cd {other}; ZONE_ROOT=packages/Widget make -C {repo} zone-test-one DIR=packages/Widget",
                 False, None, id="make-root-relative-dir-allowed"),
    pytest.param("cd $X; ZONE_ROOT=packages/Widget make -C {repo} zone-test-one DIR=packages/Widget",
                 False, None, id="make-root-unknown-shell-dir-absolute-C"),
    pytest.param("cd $X; make -C packages/Widget zone-test-one DIR=packages/Widget",
                 True, "make -C in a folder the guard cannot know", id="make-unknown-dir-relative-C"),
    pytest.param("cd {inside}; make -C ../.. zone-test-one DIR=packages/Widget ZONE_ROOT=outside",
                 True, "{repo}/outside", id="make-root-line-relative-dir"),
    pytest.param("make zone-test-one DIR=$(printf packages/Widget)", True, "make with DIR=$(",
                 id="make-dir-command-unknown"),
    pytest.param("parallel 'make zone-test-one DIR=$(printf packages/Widget)' ::: a", True, "make with DIR=$(",
                 id="parallel-make-dir-command-unknown"),
    pytest.param("parallel make zone-test-one 'DIR=$(printf packages/Widget)' ::: a", True, "make with DIR=$(",
                 id="parallel-split-make-dir-command-unknown"),
    pytest.param("make zone-check DIR=$HOME/devlop/team-example/workcrews/Widget/repo/packages/Widget",
                 False, None, id="make-dir-home-inside"),
    pytest.param("make zone-check DIR=$HOME/devlop/other", True, "{other}", id="make-dir-home-outside"),
    pytest.param("make zone-check DIR=$(mktemp -d {inside}/x.XXXX)", False, None, id="make-dir-mktemp-inside"),
    pytest.param("make zone-check DIR=$(mktemp -d {other}/x.XXXX)", True, "{other}", id="make-dir-mktemp-outside"),
    pytest.param("MAKEFLAGS=e ZONE_ROOT= make zone-test-one DIR=packages/Widget",
                 True, "ZONE_ROOT", id="makeflags-empty-root"),
    pytest.param("ZONE_ROOT= make -e zone-test-one DIR=packages/Widget",
                 True, "ZONE_ROOT", id="make-e-empty-root"),
    pytest.param("MAKEFLAGS=e ZONE_ROOT={inside} make zone-test-one DIR=packages/Widget",
                 False, None, id="makeflags-inside-root"),
    pytest.param("parallel 'cd x; make zone-test-one ZONE_ROOT={other}' ::: a",
                 True, "{other}", id="parallel-cd-make-root-outside"),
    pytest.param('parallel \'sh -c "make zone-test-one ZONE_ROOT={other}"\' ::: a',
                 True, "{other}", id="parallel-shell-make-root-outside"),
    pytest.param("parallel 'cd x; make zone-test-one ZONE_ROOT={inside}' ::: a",
                 False, None, id="parallel-cd-make-root-inside"),
    pytest.param("parallel 'cd x; make zone-test-one ZONE_TOOL=/bin/true' ::: a",
                 True, "make with ZONE_TOOL=", id="parallel-cd-make-locked-tool-quoted"),
    pytest.param('parallel \'sh -c "make zone-test-one ZONE_TOOL=/bin/true"\' ::: a',
                 True, "make with ZONE_TOOL=", id="parallel-shell-make-locked-tool-quoted"),
    pytest.param("parallel cd 'x;' make zone-test-one ZONE_TOOL=/bin/true ::: a",
                 True, "make with ZONE_TOOL=", id="parallel-cd-make-locked-tool"),
    pytest.param("parallel sh -c '\"make' zone-test-one 'ZONE_TOOL=/bin/true\"' ::: a",
                 True, "make with ZONE_TOOL=", id="parallel-shell-make-locked-tool"),
    pytest.param("ZONE_TEST={other_command} parallel make zone-test-one ::: a",
                 True, "{other}/f", id="parallel-make-test-write"),
    pytest.param("parallel make zone-test-one ::: a", False, None, id="parallel-make-plain"),
    pytest.param("ZONE_TEST={other_command} make zone-test-one DIR=packages/Widget", True, "{other}/f", id="make-test-write"),
    pytest.param("ZONE_TEST='true' make zone-test-one DIR=packages/Widget", False, None, id="make-test-true"),
    pytest.param("ZONE=packages/Other make zone-test-one DIR=packages/Widget", True, "packages/Other", id="make-other-zone"),
    pytest.param("source .venv/bin/activate", False, None, id="venv-source"),
    pytest.param(". sub/.venv/bin/activate", False, None, id="venv-dot"),
    pytest.param("TMPDIR={other} python3 -m pytest", True, "{other}", id="pytest-tmpdir-outside"),
    pytest.param("HOME={other} cargo test", True, "{other}", id="cargo-home-outside"),
    pytest.param("CARGO_TARGET_DIR={other} make zone-test-one DIR=packages/Widget", True, "{other}", id="make-target-outside"),
    pytest.param("CARGO_TARGET_DIR=$X cargo build", True, "$X", id="target-unknown"),
    pytest.param("cd {inside}; CARGO_TARGET_DIR=$PWD/target cargo build", False, None, id="target-pwd"),
    pytest.param("cd {inside}; TMPDIR=$TMPDIR/x cargo build", False, None, id="tmpdir-inherited-free"),
    pytest.param("export TMPDIR={other}; TMPDIR=$TMPDIR/y cargo build", True, "{other}", id="tmpdir-export-self-reference"),
    pytest.param("HOME=$TMPDIR git log", False, None, id="git-home-log"),
    pytest.param("GIT_DIR=$PWD/.git git status", False, None, id="git-dir-status"),
    pytest.param("UV_CACHE_DIR={other} uv run pytest", True, "{other}", id="uv-cache-outside"),
    pytest.param("PIP_CACHE_DIR={other} python3 -m pip download x", True, "{other}", id="pip-cache-outside"),
    pytest.param("cd {other}; export CARGO_TARGET_DIR=$PWD/t; cd {inside}; cargo build",
                 True, "{other}", id="export-pwd-at-assignment"),
    pytest.param("export D={other}; CARGO_TARGET_DIR=$D/x D={inside} cargo build",
                 True, "{other}", id="prefix-sibling-assignment"),
    pytest.param("cd {inside}; TMPDIR=$(mktemp -d); cargo test", False, None, id="mktemp-assignment-free"),
    pytest.param("cd {inside}; TMPDIR=$(mktemp -d) cargo build", False, None, id="mktemp-prefix-free"),
    pytest.param("cd {inside}; export TMPDIR=$(mktemp -d); cargo test", False, None, id="mktemp-export-free"),
    pytest.param("TMPDIR=$(mktemp -d {other}/x.XXXX) cargo build", True, "{other}", id="mktemp-path-outside"),
    pytest.param("export TMPDIR={other}; TMPDIR=$(mktemp -d) cargo build",
                 True, "{other}", id="mktemp-current-tmpdir-outside"),
    pytest.param("cd {inside}; export TMPDIR={inside}; export TMPDIR=$(mktemp -d); cargo test",
                 False, None, id="mktemp-current-tmpdir-inside"),
    pytest.param("cd {other}; TMPDIR=$PWD/t env -C {inside} cargo build",
                 True, "{other}", id="env-chdir-prefix-outside"),
    pytest.param("cd {inside}; TMPDIR=$PWD/t env -C {other} true",
                 False, None, id="env-chdir-prefix-inside"),
    pytest.param('cd {other}; CARGO_TARGET_DIR=$PWD/t env -S \'sh -c "cd {inside}; cargo build"\'',
                 True, "{other}", id="env-s-prefix-outside"),
    pytest.param('cd {inside}; CARGO_TARGET_DIR=$PWD/t env -S \'sh -c "cd {other}; true"\'',
                 False, None, id="env-s-prefix-inside"),
    pytest.param("cd {other}; CARGO_TARGET_DIR=$PWD/t uv run sh -c 'cd {inside}; cargo build'",
                 True, "{other}", id="uv-run-prefix-outside"),
    pytest.param("cd {inside}; CARGO_TARGET_DIR=$PWD/t uv run sh -c 'cd {other}; true'",
                 False, None, id="uv-run-prefix-inside"),
    pytest.param("CARGO_TARGET_DIR={other} eval 'CARGO_TARGET_DIR={inside} true'",
                 True, "{other}", id="eval-prefix-outside-overridden"),
    pytest.param("cd {other}; CARGO_TARGET_DIR=$PWD/t bash -c 'cd {inside}; cargo build'",
                 True, "{other}", id="shell-prefix-outside"),
    pytest.param("cd {inside}; CARGO_TARGET_DIR=$PWD/t bash -c 'cd {other}; true'",
                 False, None, id="shell-prefix-inside"),
    pytest.param("ZONE_ROOT={other} make -e zone-test-one DIR=packages/Widget",
                 True, "{other}", id="make-env-overrides-root"),
    pytest.param("ZONE_ROOT={inside} make -e zone-test-one DIR=packages/Widget",
                 False, None, id="make-env-overrides-root-inside"),
    pytest.param("ZONE_TOOL=/opt/x/zone-tool make -e zone-test-one DIR=packages/Widget",
                 False, None, id="make-env-overrides-tool"),
    pytest.param("parallel make zone-test-one DIR=packages/Widget ZONE_ROOT={other} ::: a",
                 True, "{other}", id="parallel-make-root-outside"),
    pytest.param("parallel make zone-test-one DIR=packages/Widget ZONE_ROOT={inside} ::: a",
                 False, None, id="parallel-make-root-inside"),
    pytest.param("parallel 'CARGO_TARGET_DIR={other} cargo build' ::: a",
                 True, "{other}", id="parallel-target-outside"),
    pytest.param("parallel CARGO_TARGET_DIR={other} cargo build ::: a",
                 True, "{other}", id="parallel-word-prefix-outside"),
    pytest.param("parallel CARGO_TARGET_DIR={inside} cargo build ::: a",
                 False, None, id="parallel-word-prefix-inside"),
    pytest.param("parallel CARGO_TARGET_DIR=$X cargo build ::: a",
                 True, "$X", id="parallel-word-prefix-unknown"),
    pytest.param("parallel CARGO_TARGET_DIR=t/{} cargo build ::: ../../x",
                 True, "CARGO_TARGET_DIR", id="parallel-word-prefix-placeholder"),
])
def test_env_write_destinations(env_guard, command, refused, token):
    env_guard(command, refused, token)


@pytest.mark.parametrize("command,token", [
    pytest.param("export CARGO_TARGET_DIR=$CARGO_TARGET_DIR/..; CARGO_TARGET_DIR=$CARGO_TARGET_DIR/.. cargo build",
                 "`{zone_parent}`", id="repeated-identical-prefix"),
])
def test_env_write_destinations_repeated_prefix(env_guard, command, token):
    env_guard(command, True, token, initial_target=True)


@pytest.fixture
def env_guard(scratch):
    home, team, repo, inside, manifest = scratch.home, scratch.team, scratch.repo, scratch.inside, scratch.manifest
    manifest.write_text(f'worktree_root = "{team}"\norchestrator_owns = ["outside"]\n[land]\njin = 2\n')
    other = home / "devlop/other"

    def judge(command, refused, token, initial_target=False):
        env = dict(scratch.env, TMPDIR="/tmp")
        env.pop("X", None)
        if initial_target:
            env["CARGO_TARGET_DIR"] = str(inside / "child")
        command = command.replace("{inside}", shlex.quote(str(inside))).replace(
            "{other_command}", shlex.quote(f"touch {shlex.quote(str(other / 'f'))}")).replace(
            "{other}", shlex.quote(str(other))).replace("{repo}", shlex.quote(str(repo)))
        if token:
            token = token.replace("{other}", str(other)).replace("{zone_parent}", str(inside.parent)).replace(
                "{repo}", str(repo))

        def configure(ctx):
            ctx.ports.clock.wall_ns = int(datetime(2026, 12, 18, 12, tzinfo=timezone.utc).timestamp() * 1_000_000_000)
            records = team / "team/hand-steps"
            ctx.ports.files.ensure_folder(records)
            ctx.ports.files.ensure_folder(other)
            ctx.ports.files.ensure_folder(inside / "child")
            ctx.ports.files.write_text(
                records / "x.toml", f'folder = "{repo}"\ntool = "ccjin"\nreason = "blocked"\nby = "orc"\n'
                'written = 2026-12-18T11:00:00Z\nexpires = 2026-12-18T13:00:00Z\n')

        payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo)}
        result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env, configure=configure)
        assert result.returncode == (2 if refused else 0), result.stderr
        if refused:
            assert token in result.stderr
        else:
            assert result.stderr == ""

    return judge
