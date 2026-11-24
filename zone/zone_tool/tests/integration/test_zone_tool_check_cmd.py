"""Type-check scope and cache behavior through the zone-tool check command."""
import json
import os
import shlex
import subprocess

import pytest


@pytest.mark.parametrize("steps,expected_codes,expected_runs", [
    pytest.param([("a", "pk/A", None, None), ("b", "pk/A", None, None)], [0, 1], ["a|pk/A|unit", "b|pk/A|unit"],
                 id="changed-command"),
    pytest.param([("a", "pk/A", None, None)] * 2, [0, 0], ["a|pk/A|unit"], id="same-command"),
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
def test_check_cache(cli_repo, tmp_path, steps, expected_codes, expected_runs):
    """Each step: (check script, DIR, GROUP, CODETEAM_TEST_GROUP); None sets neither, so the check gets the run's
    group (CODETEAM_TEST_GROUP, else unit), and a caller's GROUP is kept. "legacy" reruns b after its saved result
    is rewritten as a clean one with no command (a guard file from before commands were kept); DIR "edit" changes
    pk/A/test_a.py and checks pk/A."""
    repo, env, tool, _ = cli_repo
    log = tmp_path / "checks.log"
    for name, status in (("a", 0), ("b", 1)):
        (tmp_path / name).write_text(f"#!/bin/sh\nprintf '%s|%s|%s\\n' {name} \"$DIR\" \"${{GROUP-unset}}\" >> '{log}'\n"
                                     f"exit {status}\n")
        (tmp_path / name).chmod(0o755)
    codes = []
    for name, directory, group, test_group in steps:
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
        env["ZONE_CHECK_CMD"] = str(tmp_path / name)
        if test_group is None:
            env.pop("CODETEAM_TEST_GROUP", None)
        else:
            env["CODETEAM_TEST_GROUP"] = test_group
        result = tool("check", directory, group=group)
        codes.append(result.returncode)
        assert ("zone-check: clean" if name == "a" else "zone-check: FAILS") in result.stdout
    assert codes == expected_codes
    assert log.read_text().splitlines() == expected_runs
    if ("a", "edit", None, None) in steps:
        # The check on the changed tree drops every other scope's cached result: only pk/A's is kept.
        assert set(json.loads((repo / ".git/codeteam-test-guards.json").read_text())["checks"]) == {"pk/A"}


def test_check_target_cache(cli_repo, tmp_path, root):
    repo, env, _, git = cli_repo
    (repo / "crates/x").mkdir(parents=True)
    (repo / "crates/x/Cargo.toml").write_text('[package]\nname = "x"\nversion = "0.1.0"\n')
    git("add", "crates/x/Cargo.toml")
    git("commit", "-qm", "add crate")
    cargo_log = tmp_path / "cargo.log"
    cargo_log.write_text("")
    cargo = tmp_path / "cargo"
    cargo.write_text('#!/bin/sh\npwd >> "$CARGO_CWD"\nprintf "%s\\n" "$@" >> "$CARGO_LOG"\n')
    cargo.chmod(0o755)
    native_log = tmp_path / "native.log"
    native = tmp_path / "native"
    native.write_text('#!/bin/sh\nprintf "%s\\n" "$@" >> "$NATIVE_LOG"\n')
    native.chmod(0o755)
    env.pop("TARGET", None)
    env.update(MAKEFILES=str(root / "zone/zone.mk"), ZONE_TOOL=str(root / "bin/zone-tool"),
               CODETEAM_HOME=str(root), CODETEAM_SLOT_HELD="1", PATH=f"{tmp_path}{os.pathsep}{env['PATH']}",
               CARGO_LOG=str(cargo_log), CARGO_CWD=str(tmp_path / "cargo-cwd"), NATIVE_LOG=str(native_log))
    command = ["make", "--no-print-directory", "zone-check", "DIR=crates/x"]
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
