# codechi:test zit
import json
import os
import re
import shlex
import subprocess
import sys

import pytest
from dan.paths.env_name import env_name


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
    env = {name: value for name, value in os.environ.items()
           if not name.startswith((env_name("CODETEAM_ZONE").removesuffix("ZONE"), "MAPPED_", "ZONE_", "MAKE", "GIT_"))
           and name not in ("MFLAGS", "GROUP", "PYTEST_ARGS", "PYTEST_ADDOPTS", "SWIFT_TEST_ARGS", "CARGO_TEST_ARGS")}
    repo = tmp_path / "repo"
    repo.mkdir()
    files = ["KIT/Package.swift"]
    if nested:
        files += ["KIT/rust/Cargo.toml", "KIT/rust/schema-migrations/tests/integration/main.rs"]
        if tracked:
            files.append("KIT/rust/schema-migrations/Cargo.toml")
    for name in files:
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("fixture\n")
    subprocess.run(["git", "init", "-q", str(repo)], env=env, check=True)
    subprocess.run(["git", "-C", str(repo), "add", "-f", "--", *files], env=env, check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "commit", "-q", "-m", "initial"], env=env, check=True)
    if nested and not tracked:
        (repo / "KIT/rust/schema-migrations/Cargo.toml").write_text("fixture\n")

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
        queue = tmp_path / "queue"
        queue.mkdir()
        env[env_name("CODETEAM_QUEUE_DIR")] = str(queue)
        env["REAL_WAIT"] = "1"
        for ticket in tickets:
            if ticket.isdigit():
                continue
            parent = ticket.endswith("003")
            state = "queued" if (mode in ("parent-queued-child-fail", "parent-queued-child-submit-fail") and parent or
                                 mode == "parent-pass-child-queued" and not parent) else "done"
            code = 1 if (mode == "parent-fail" or mode == "parent-queued-child-fail" and not parent) else 0
            job = {"ticket": ticket, "kind": "run", "class": "dev", "state": state, "submitted": 1,
                   "key": "k", "command": [], "worktree": str(repo), "test_flags": [], "record": None,
                   "exit": code, "tool": str(root / "bin/zone-tool"), "env": {}}
            (queue / f"{ticket}.json").write_text(json.dumps(job))
    if mode == "jin":
        manifest = tmp_path / "team.toml"
        manifest.write_text('root_files = ["jin.toml"]\n[land]\njin = 2\n')
        env[env_name("CODETEAM_MANIFEST")] = str(manifest)
    result = subprocess.run(["/usr/bin/make", "-s", "-f", str(root / "zone/zone.mk"),
                             "zone-test-one", f"DIR={directory}"],
                            cwd=repo, env=env, text=True, capture_output=True)
    jobs = [part.splitlines() for part in log.read_text().split("JOB-END\n") if part]
    submits = [job for job in jobs if job[:2] == ["job", "submit"]]
    assert [job[job.index("--scope") + 1] for job in submits] == scopes
    keys = [job[job.index("--key") + 1] for job in submits]
    assert len(set(keys)) == len(scopes)
    assert all(key.startswith(f"one {scope}") for key, scope in zip(keys, scopes))
    if mode in ("child-dir", "child-dir-custom"):
        custom = {
            "KIT": ["custom-runner", "--dir", "KIT", "DIR=KIT"],
            "KIT/rust": ["custom-runner", "--dir", "KIT/rust", "DIR=KIT/rust"],
            "KIT/rust/schema-migrations": ["custom-runner", "--dir", "KIT/rust/schema-migrations",
                                           "DIR=KIT/rust/schema-migrations"],
        }
        for job, scope in zip(submits, scopes):
            assert job[-3:-1] == ["sh", "-c"]
            tokens = shlex.split(job[-1])
            assert f"DIR={scope}" in tokens
            if scope != "KIT":
                assert "DIR=KIT" not in tokens
            if mode == "child-dir-custom":
                assert tokens == custom[scope]
            else:
                assert tokens[1:] == ["--no-print-directory", "test-one", f"DIR={scope}"]
    if mode == "jin":
        assert submits[0][-3:] == ["sh", "-c", f"{stub} test-one KIT"]
    if mode in ("waiting", "mixed", "answered", "parent-waiting", "parent-waiting-children-waiting",
                "parent-pass", "parent-fail", "parent-pass-child-queued", "parent-queued-child-fail",
                "child-submit-fail", "parent-queued-child-submit-fail", "parent-broken-child-submit-fail"):
        assert submits[0][submits[0].index("--wait") + 1] == wait
        assert [job[job.index("--wait") + 1] for job in submits[1:]] == ["1", "1"]
    waits = [job for job in jobs if job[:2] == ["job", "wait-all"]]
    assert not any(job[:2] == ["job", "wait"] for job in jobs)
    if tickets:
        assert len(waits) == 1
        assert waits[0][:3] == ["job", "wait-all", "--since"]
        assert re.fullmatch(r"[0-9]+", waits[0][3])
        assert waits[0][4:] == ["--max", wait, *tickets]
        assert "WAITING: zone-tool job wait" not in result.stdout.split("WAIT-ALL-CALLED")[0]
        assert "WAIT-ALL-CALLED" in result.stdout
    else:
        assert waits == []
    lines = result.stdout.splitlines()
    assert not any(line.startswith("zone-test-exit") for line in lines)
    waiting =[index for index, line in enumerate(lines) if line.startswith("WAITING:")]
    if waiting:
        assert all(line.startswith("WAITING:") for line in lines[waiting[0]:])
    if mode in ("parent-waiting", "parent-waiting-children-waiting"):
        assert lines.count("WAITING: zone-tool job wait 20260101-000000-000003") == 1
    if mode in ("parent-pass", "parent-fail", "parent-pass-child-queued", "parent-queued-child-fail"):
        summary = "zone-test: FAIL (exit 1)" if mode in ("parent-fail", "parent-queued-child-fail") else "zone-test: PASS (exit 0)"
        assert summary in lines
        if mode == "parent-pass-child-queued":
            assert lines[-1] == "WAITING: zone-tool job wait 20260101-000000-000001"
        elif mode == "parent-queued-child-fail":
            assert lines[-1] == "WAITING: zone-tool job wait 20260101-000000-000003"
        else:
            assert lines[-1] == summary
    if mode in ("child-submit-fail", "parent-queued-child-submit-fail", "parent-broken-child-submit-fail"):
        assert "zone-test: FAIL (exit 1)" in lines
    if mode == "parent-queued-child-submit-fail":
        assert lines[-1] == "WAITING: zone-tool job wait 20260101-000000-000003"
    assert result.returncode == (2 if wait_exit else 0), (result.stdout, result.stderr)
    errors = result.stderr.splitlines()
    if wait_exit:
        assert errors[-1] == f"make: *** [zone-test-one] Error {wait_exit}"
    else:
        assert not any(line.startswith("make: ***") for line in errors)
