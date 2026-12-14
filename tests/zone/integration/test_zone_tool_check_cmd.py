"""Type-check scope, GROUP and cache behavior through make and the zone-tool check command."""
import json
import shlex
import subprocess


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
