# codechi:test zit
import shlex
import subprocess
import sys

import pytest
from dan.paths.env_name import env_name

from .assert_exit import _assert_exit
from .assert_submits import _assert_submits
from .assert_summary import _assert_summary
from .assert_waiting_lines import _assert_waiting_lines
from .assert_waits import _assert_waits
from .kit_crates_setup import _clean_env, _seed_queue, _seed_repo


@pytest.mark.parametrize("nested, tracked, directory, scopes, mode, wait, wait_exit, tickets", [
    pytest.param(True, True, "KIT", ["KIT", "KIT/rust", "KIT/rust/schema-migrations"], "normal", "0", 0, [],
                 id="schema-migrations-tracked"),
    pytest.param(True, True, "KIT", ["KIT", "KIT/rust", "KIT/rust/schema-migrations"], "child-dir", "0", 0, [],
                 id="child-dir-default"),
    pytest.param(True, True, "KIT", ["KIT", "KIT/rust", "KIT/rust/schema-migrations"], "child-dir-custom", "0", 0, [],
                 id="child-dir-custom"),
    pytest.param(False, True, "KIT", ["KIT"], "normal", "0", 0, [], id="swift-only"),
    pytest.param(True, True, "KIT/rust/schema-migrations", ["KIT/rust/schema-migrations"], "normal", "0", 0, [],
                 id="schema-migrations-direct"),
    pytest.param(True, False, "KIT", ["KIT", "KIT/rust"], "normal", "0", 0, [],
                 id="schema-migrations-untracked"),
    pytest.param(True, True, "KIT", ["KIT", "KIT/rust", "KIT/rust/schema-migrations"], "waiting", "17", 0,
                 ["20260101-000000-000001", "20260101-000000-000002"], id="children-wait-success"),
    pytest.param(True, True, "KIT", ["KIT", "KIT/rust", "KIT/rust/schema-migrations"], "waiting", "17", 1,
                 ["20260101-000000-000001", "20260101-000000-000002"], id="children-wait-failure"),
    pytest.param(True, True, "KIT", ["KIT", "KIT/rust", "KIT/rust/schema-migrations"], "mixed", "17", 0,
                 ["20260101-000000-000002"], id="answered-child-excluded"),
    pytest.param(True, True, "KIT", ["KIT", "KIT/rust", "KIT/rust/schema-migrations"], "answered", "17", 0, [],
                 id="all-children-answered"),
    pytest.param(True, True, "KIT", ["KIT", "KIT/rust", "KIT/rust/schema-migrations"],
                 "parent-waiting-children-waiting", "17", 4,
                 ["20260101-000000-000003", "20260101-000000-000001", "20260101-000000-000002"],
                 id="parent-and-children-waiting"),
    pytest.param(True, True, "KIT", ["KIT", "KIT/rust", "KIT/rust/schema-migrations"],
                 "parent-waiting", "17", 4, ["20260101-000000-000003"],
                 id="parent-waiting-children-answered"),
    pytest.param(True, True, "KIT", ["KIT", "KIT/rust", "KIT/rust/schema-migrations"],
                 "parent-pass", "1", 0, ["20260101-000000-000003"], id="parent-settles-pass"),
    pytest.param(True, True, "KIT", ["KIT", "KIT/rust", "KIT/rust/schema-migrations"],
                 "parent-fail", "1", 1, ["20260101-000000-000003"], id="parent-settles-fail"),
    pytest.param(True, True, "KIT", ["KIT", "KIT/rust", "KIT/rust/schema-migrations"],
                 "parent-pass-child-queued", "1", 4,
                 ["20260101-000000-000003", "20260101-000000-000001"], id="parent-pass-child-waits"),
    pytest.param(True, True, "KIT", ["KIT", "KIT/rust", "KIT/rust/schema-migrations"],
                 "parent-queued-child-fail", "1", 1,
                 ["20260101-000000-000003", "20260101-000000-000001"], id="parent-waits-child-fails"),
    pytest.param(True, True, "KIT", ["KIT", "KIT/rust", "KIT/rust/schema-migrations"],
                 "child-submit-fail", "17", 1, ["1"], id="child-submits-fail"),
    pytest.param(True, True, "KIT", ["KIT", "KIT/rust", "KIT/rust/schema-migrations"],
                 "parent-queued-child-submit-fail", "1", 1,
                 ["20260101-000000-000003", "1"], id="parent-waits-child-submits-fail"),
    pytest.param(True, True, "KIT", ["KIT", "KIT/rust", "KIT/rust/schema-migrations"],
                 "parent-broken-child-submit-fail", "17", 3, ["3", "1"], id="parent-broken-child-submits-fail"),
    pytest.param(True, True, "KIT", ["KIT"], "jin", "17", 0, [], id="jin-team-no-children"),
    pytest.param(True, True, ".", ["."], "root", "17", 0, [], id="root-dot"),
    pytest.param(True, True, "{repo}", ["{repo}"], "root", "17", 0, [], id="root-absolute"),
    pytest.param(True, True, "{repo}/", ["{repo}/"], "root", "17", 0, [], id="root-absolute-slash"),
])
def test_zone_test_one_kit_crates(root, tmp_path, nested, tracked, directory, scopes, mode, wait, wait_exit, tickets):
    env = _clean_env()
    repo = tmp_path / "repo"
    _seed_repo(repo, env, nested, tracked)

    log = tmp_path / "jobs"
    log.write_text("")
    stub = tmp_path / "zone-tool"
    stub.write_text(f'''#!/bin/sh
if [ "$1" = kit-crates ] || [ "$1" = jin-team ]; then exec {shlex.quote(sys.executable)} {shlex.quote(str(root / "bin/zone-tool"))} "$@"; fi
if [ "$1" = job ]; then printf "%s\\n" "$@" JOB-END >> {shlex.quote(str(log))}; fi
if [ "$1 $2" = "job wait-all" ]; then
    echo WAIT-ALL-CALLED
    if [ "$REAL_WAIT" = 1 ]; then exec {shlex.quote(sys.executable)} {shlex.quote(str(root / "bin/zone-tool"))} "$@"; fi
    if [ "$WAIT_EXIT" = 4 ]; then
        for arg in "$@"; do
            case "$arg" in 20260101-*) echo "WAITING: zone-tool job wait $arg" ;; esac
        done
    fi
    exit "$WAIT_EXIT"
fi
if [ "$1 $2" = "job submit" ]; then
    previous=
    for arg in "$@"; do
        if [ "$previous" = --scope ]; then scope=$arg; break; fi
        previous=$arg
    done
    case "$scope:$MODE" in
        KIT/rust:child-submit-fail|KIT/rust:parent-queued-child-submit-fail|KIT/rust:parent-broken-child-submit-fail) echo 'zone-test: FAIL (exit 1)'; exit 1 ;;
        KIT:parent-broken-child-submit-fail) echo 'BROKEN: fixture'; exit 3 ;;
        KIT:parent-waiting|KIT:parent-waiting-children-waiting|KIT:parent-pass|KIT:parent-fail|KIT:parent-pass-child-queued|KIT:parent-queued-child-fail|KIT:parent-queued-child-submit-fail) ticket=20260101-000000-000003 ;;
        KIT/rust:waiting|KIT/rust:parent-waiting-children-waiting|KIT/rust:parent-pass-child-queued|KIT/rust:parent-queued-child-fail) ticket=20260101-000000-000001 ;;
        KIT/rust/schema-migrations:waiting|KIT/rust/schema-migrations:mixed|KIT/rust/schema-migrations:parent-waiting-children-waiting) ticket=20260101-000000-000002 ;;
        *) exit 0 ;;
    esac
    echo "WAITING: zone-tool job wait $ticket"
    exit 4
fi
''')
    stub.chmod(0o755)
    directory = directory.format(repo=repo)
    scopes = [scope.format(repo=repo) for scope in scopes]
    env.update(ZONE_JOB_WAIT=wait, ZONE_TOOL=str(stub), MODE=mode, WAIT_EXIT=str(wait_exit), REAL_WAIT="0")
    if mode == "child-dir-custom":
        env["ZONE_TEST_ONE_CMD"] = "custom-runner --dir $(DIR) DIR=$(DIR)"
    if mode in ("parent-pass", "parent-fail", "parent-pass-child-queued", "parent-queued-child-fail",
                "child-submit-fail", "parent-queued-child-submit-fail", "parent-broken-child-submit-fail"):
        _seed_queue(root, tmp_path, repo, env, mode, tickets)
    if mode == "jin":
        manifest = tmp_path / "team.toml"
        manifest.write_text('root_files = ["jin.toml"]\n[land]\njin = 2\n')
        env[env_name("CODETEAM_MANIFEST")] = str(manifest)
    result = subprocess.run(["/usr/bin/make", "-s", "-f", str(root / "zone/zone.mk"),
                             "zone-test-one", f"DIR={directory}"],
                            cwd=repo, env=env, text=True, capture_output=True)
    jobs = [part.splitlines() for part in log.read_text().split("JOB-END\n") if part]
    submits = [job for job in jobs if job[:2] == ["job", "submit"]]
    _assert_submits(submits, scopes, mode, wait, stub)
    _assert_waits(jobs, result, wait, tickets)
    lines = result.stdout.splitlines()
    _assert_waiting_lines(lines, mode)
    _assert_summary(lines, mode)
    _assert_exit(result, wait_exit)
