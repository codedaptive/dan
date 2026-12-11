"""Type-check scope, GROUP and cache behavior through the zone-tool check command and `make zone-check`, and
checker_identity on file contents and an unreadable file (called directly)."""
import json
import os
import shlex
import subprocess

import pytest

from zone_tool.check_could_not_run import CHECK_COULD_NOT_RUN
from zone_tool.checker_identity import checker_identity
from zone_tool.guard_run import guard_run
from zone_tool.run_check import run_check


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read mode-000 files")
def test_checker_identity_unreadable_file(tmp_path):
    secret = tmp_path / "secret"
    secret.write_text("secret contents")
    readable = checker_identity(tmp_path, "cat secret")
    st = secret.stat()
    secret.write_text("public contents")  # the same length, and the mtime is put back: only the bytes differ
    os.utime(secret, ns=(st.st_atime_ns, st.st_mtime_ns))
    rewritten = checker_identity(tmp_path, "cat secret")
    assert rewritten != readable
    secret.chmod(0o000)
    try:
        unreadable = checker_identity(tmp_path, "cat secret")
        secret.unlink()
        deleted = checker_identity(tmp_path, "cat secret")
        assert len(unreadable) == 64 and all(c in "0123456789abcdef" for c in unreadable)
        assert unreadable != deleted
        assert unreadable != readable
    finally:
        if secret.exists():
            secret.chmod(0o600)


@pytest.mark.parametrize("steps,expected_codes,expected_runs", [
    pytest.param([("a", "pk/A", None, None), ("b", "pk/A", None, None)], [0, 1], ["a|pk/A|unit", "b|pk/A|unit"],
                 id="changed-command"),
    pytest.param([("a", "pk/A", None, None)] * 2, [0, 0], ["a|pk/A|unit"], id="same-command"),
    pytest.param([("a-broken", "pk/A", None, None), ("upgrade", "pk/A", None, None)], [0, 1],
                 ["a|pk/A|unit"], id="earlier-checker-not-reused"),
    pytest.param([("b", "pk/A", None, None), ("legacy", "pk/A", None, None)], [1, 1], ["b|pk/A|unit", "b|pk/A|unit"],
                 id="legacy-no-command"),
    pytest.param([("a", d, None, None) for d in ("pk/A", "pk/B", "pk/A", "pk/B", "edit")], [0, 0, 0, 0, 0],
                 ["a|pk/A|unit", "a|pk/B|unit", "a|pk/A|unit"], id="scopes-and-tree"),
    pytest.param([("b", "pk/A", None, None)] * 2, [1, 1], ["b|pk/A|unit", "b|pk/A|unit"], id="failed-not-reused"),
    pytest.param([("a", "pk/A", g, None) for g in (None, None, "integration", "integration", None)], [0, 0, 0, 0, 0],
                 ["a|pk/A|unit", "a|pk/A|integration"], id="unit-to-integration"),
    pytest.param([("a", "pk/A", g, None) for g in ("integration", None)], [0, 0],
                 ["a|pk/A|integration", "a|pk/A|unit"], id="integration-to-unit"),
    pytest.param([("a", "pk/A", None, "integration")], [0], ["a|pk/A|integration"], id="run-group-default"),
    pytest.param([("a", "pk/A", "unit", "integration")], [0], ["a|pk/A|unit"], id="caller-group-kept"),
])
def test_check_cache(cli_repo, tmp_path, root, steps, expected_codes, expected_runs):
    """Each step: (check script, DIR, GROUP, CODETEAM_TEST_GROUP); None sets neither, so the check gets the run's
    group (CODETEAM_TEST_GROUP, else unit), and a caller's GROUP is kept. "legacy" reruns b after its saved result
    is rewritten as a clean one with no command (a guard file from before commands were kept); DIR "edit" changes
    pk/A/test_a.py and checks pk/A. "a-broken" checks a syntax error with a; "upgrade" replaces a in place
    with the real Python checker and checks the unchanged tree."""
    repo, env, tool, _ = cli_repo
    log = tmp_path / "checks.log"
    log.write_text("")
    for name, status in (("a", 0), ("b", 1)):
        (tmp_path / name).write_text(f"#!/bin/sh\nprintf '%s|%s|%s\\n' {name} \"$DIR\" \"${{GROUP-unset}}\" >> '{log}'\n"
                                     f"exit {status}\n")
        (tmp_path / name).chmod(0o755)
    codes = []
    for (name, directory, group, test_group), expected_code in zip(steps, expected_codes):
        if name == "a-broken":
            (repo / "pk/A/test_a.py").write_text("def broken(:\n")
        if name == "upgrade":
            (tmp_path / "a").write_bytes((root / "bin/py-syntax-check").read_bytes())
        if name == "legacy":
            guards = repo / ".git/codeteam-test-guards.json"
            state = json.loads(guards.read_text())
            state["checks"]["pk/A"]["ok"] = True
            del state["checks"]["pk/A"]["cmd"]
            guards.write_text(json.dumps(state))
            name = "b"
        if directory == "edit":
            (repo / "pk/A/test_a.py").write_text("changed\n")
            directory = "pk/A"
        env["ZONE_CHECK_CMD"] = str(tmp_path / ("a" if name in ("a-broken", "upgrade") else name))
        if test_group is None:
            env.pop("CODETEAM_TEST_GROUP", None)
        else:
            env["CODETEAM_TEST_GROUP"] = test_group
        result = tool("check", directory, group=group)
        codes.append(result.returncode)
        assert ("zone-check: clean" if expected_code == 0 else "zone-check: FAILS") in result.stdout
        if name == "upgrade":
            assert "pk/A/test_a.py" in result.stdout
    assert codes == expected_codes
    assert log.read_text().splitlines() == expected_runs
    if ("a", "edit", None, None) in steps:
        # The check on the changed tree drops every other scope's cached result: only pk/A's is kept.
        assert set(json.loads((repo / ".git/codeteam-test-guards.json").read_text())["checks"]) == {"pk/A"}


@pytest.mark.parametrize("extra_env,steps,expected_runs", [
    pytest.param({}, ["make"], ["a|pk/A|unset"], id="no-group"),
    pytest.param({"GROUP": "integration"}, ["make"], ["a|pk/A|unset"], id="environment-group"),
    pytest.param({"CODETEAM_TEST_GROUP": "integration"}, ["make"], ["a|pk/A|unset"], id="environment-test-group"),
    pytest.param({}, ["make-group"], ["a|pk/A|integration"], id="command-line-group"),
    pytest.param({}, ["make", "direct", "make"], ["a|pk/A|unset", "a|pk/A|unit"], id="make-direct-make"),
    pytest.param({}, ["direct", "make"], ["a|pk/A|unit", "a|pk/A|unset"], id="direct-make"),
    pytest.param({"ZONE_CHECK_ALL_GROUPS": "1"}, ["direct"], ["a|pk/A|unit"],
                 id="direct-ignores-environment-word"),
])
def test_make_check_group_scope(cli_repo, tmp_path, root, extra_env, steps, expected_runs):
    repo, env, tool, _ = cli_repo
    log = tmp_path / "checks.log"
    script = tmp_path / "a"
    script.write_text(f"#!/bin/sh\nprintf 'a|%s|%s\\n' \"$DIR\" \"${{GROUP-unset}}\" >> '{log}'\n")
    script.chmod(0o755)
    env.update(MAKEFILES=str(root / "zone/zone.mk"), ZONE_TOOL=str(root / "bin/zone-tool"),
               ZONE_CHECK_CMD=str(script), **extra_env)
    for step in steps:
        if step == "direct":
            result = tool("check", "pk/A")
        else:
            command = ["make", "--no-print-directory", "zone-check", "DIR=pk/A"]
            if step == "make-group":
                command.append("GROUP=integration")
            result = subprocess.run(command, cwd=repo, env=env, capture_output=True, text=True)
        assert result.returncode == 0, result.stdout + result.stderr
    assert log.read_text().splitlines() == expected_runs


def test_check_target_cache(target_check_repo, tmp_path, root):
    repo, env, cargo_log, native_log, native = target_check_repo
    command = ["make", "--no-print-directory", "zone-check", "DIR=crates/x"]
    result = subprocess.run(command, cwd=repo,
                            env=dict(env, TARGET="x86_64-unknown-linux-gnu", ZONE_CHECK_CMD="true"),
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert "zone-check: clean (true crates/x)" in result.stdout
    assert cargo_log.read_text().splitlines() == []
    linux = "TARGET=x86_64-unknown-linux-gnu"
    result = subprocess.run([*command, linux], cwd=repo, env=env, capture_output=True, text=True)
    assert cargo_log.read_text().splitlines() == ["check", "--manifest-path", "crates/x/Cargo.toml", "--all-targets",
                                                 "--target", "x86_64-unknown-linux-gnu"]
    assert result.returncode == 0, result.stderr
    assert "zone-check: clean" in result.stdout
    assert (tmp_path / "cargo-cwd").read_text().splitlines() == [str(repo)]
    checks = json.loads((repo / ".git/codeteam-test-guards.json").read_text())["checks"]
    assert "crates/x target=x86_64-unknown-linux-gnu" in checks
    assert shlex.split(checks["crates/x target=x86_64-unknown-linux-gnu"]["cmd"])[0] == str(
        (root / "bin/cargo").resolve())
    result = subprocess.run([*command, linux], cwd=repo, env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert cargo_log.read_text().splitlines() == ["check", "--manifest-path", "crates/x/Cargo.toml", "--all-targets",
                                                 "--target", "x86_64-unknown-linux-gnu"]
    result = subprocess.run(command, cwd=repo, env=dict(env, ZONE_CHECK_CMD=str(native)), capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert native_log.read_text().splitlines() == ["crates/x"]
    assert cargo_log.read_text().splitlines() == ["check", "--manifest-path", "crates/x/Cargo.toml", "--all-targets",
                                                 "--target", "x86_64-unknown-linux-gnu"]
    result = subprocess.run([*command, "TARGET=x86_64-pc-windows-msvc"], cwd=repo, env=env,
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert cargo_log.read_text().splitlines() == ["check", "--manifest-path", "crates/x/Cargo.toml", "--all-targets",
                                                 "--target", "x86_64-unknown-linux-gnu", "check", "--manifest-path",
                                                 "crates/x/Cargo.toml", "--all-targets", "--target",
                                                 "x86_64-pc-windows-msvc"]
    assert (tmp_path / "cargo-cwd").read_text().splitlines() == [str(repo), str(repo)]


def test_check_shows_quoted_path(cli_repo):
    _, env, tool, _ = cli_repo
    env["ZONE_CHECK_CMD"] = "true"
    result = tool("check", "pkg space")
    assert result.returncode == 0, result.stderr
    assert "zone-check: clean (true 'pkg space')" in result.stdout.splitlines()


@pytest.mark.parametrize("observation", ["refusal", "cache", "status", "check-cli"])
def test_check_exit_five_could_not_run(cli_repo, tmp_path, monkeypatch, observation):
    repo, env, tool, _ = cli_repo
    for name in list(os.environ):
        if name.startswith(("CODETEAM_", "ZONE_", "GIT_")) or name == "GROUP":
            monkeypatch.delenv(name)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("CODETEAM_TEST_GROUP", "unit")
    script = tmp_path / "check-five"
    script.write_text("#!/bin/sh\nprintf 'last-out\\n'\nprintf 'last-err\\n' >&2\nexit 5\n")
    script.chmod(0o755)
    monkeypatch.setenv("ZONE_CHECK_CMD", shlex.quote(str(script)))
    if observation == "check-cli":
        env["ZONE_CHECK_CMD"] = shlex.quote(str(script))
        result = tool("check", "pk/A")
        assert result.returncode == 7
        assert "zone-check: could not run (" in result.stdout
        assert "FAILS" not in result.stdout
        assert "last-out" in result.stdout
        assert "last-err" in result.stdout
        return
    refusal = guard_run(repo, "one pk/A", "tree", False)
    if observation == "refusal":
        assert refusal is not None and "REFUSED" in refusal
        assert "could not run" in refusal
        assert "fails on this code" not in refusal
        assert "last-out" in refusal and "last-err" in refusal
    elif observation == "cache":
        assert "pk/A" not in json.loads((repo / ".git/codeteam-test-guards.json").read_text())["checks"]
    else:
        ok, _, _ = run_check(repo, "pk/A", "tree", {})
        assert ok is CHECK_COULD_NOT_RUN
