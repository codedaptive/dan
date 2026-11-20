"""G7 commands isolate integration variables on the v5.5 contract-reach path."""
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import shlex
import subprocess
import sys
from unittest.mock import patch

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

ROOT = Path(__file__).resolve().parents[3]
loader = importlib.machinery.SourceFileLoader("cl_g7_rit_env", str(ROOT / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
sys.modules[loader.name] = cl


def isolated_env(home):
    env = {key: value for key, value in os.environ.items()
           if key != "GROUP" and not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               CODETEAM_QUEUE_DIR=str(home.parent / "build-queue"))
    return env


with patch.dict(os.environ, isolated_env(ROOT / "unused-home"), clear=True):
    loader.exec_module(cl)


@pytest.fixture
def commands(tmp_path, capsys, request):
    repo = tmp_path / "repo"
    for crate in ("store", "sync", "app"):
        folder = repo / "crates" / crate
        folder.mkdir(parents=True)
        dependencies = '\n[dev-dependencies]\nstore = { path = "../store" }\n' if crate == "app" else ""
        (folder / "Cargo.toml").write_text(f'[package]\nname = "{crate}"\nversion = "0.1.0"\n{dependencies}')
    changed = repo / "crates/store/src/schema/nodes.rs"
    changed.parent.mkdir(parents=True)
    changed.write_text("pub fn node() {}\n")
    rit = repo / "crates/app/tests/sync/main.rs"
    rit.parent.mkdir(parents=True)
    rit.write_text("#[test]\nfn rit_calls_store() {}\n")
    home = tmp_path / "home"
    home.mkdir()
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'''repo = "{repo}"
worktree_root = "{tmp_path / 'team'}"
[land]
enabled = true
v55 = true
check = ""
test = "make --no-print-directory zone-test-one DIR={{dir}} CLASS={{cls}}{getattr(request, 'param', '')}"
rit_selector = "rit_"
[land.contracts]
"crates/store/src/schema/*.rs" = ["sync"]
[[lanes]]
name = "store"
path = "."
owns = ["crates/store"]
[[lanes]]
name = "sync"
path = "."
owns = ["crates/sync", "crates/app/tests/sync"]
''')
    with patch.dict(os.environ, isolated_env(home), clear=True):
        team = cl.Team(manifest, create=True)
        steps = cl.g7_commands(team, repo, "base", ["crates/store/src/schema/nodes.rs"])
    printed = capsys.readouterr().out.splitlines()
    by_name = {step["step"]: step["command"] for step in steps}
    assert set(by_name) == {"tests store (crates/store)", "rits sync (crates/app/tests/sync)"}
    assert "CODETEAM_RIT_SELECTOR=rit_" in by_name["rits sync (crates/app/tests/sync)"]
    return repo, by_name, printed


@pytest.fixture
def make_env(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    make = bin_dir / "make"
    make.write_text('#!/bin/sh\nprintf "%s\\n" "${GROUP-}" "${CODETEAM_TEST_GROUP-}" '
                    '"${CODETEAM_RIT_SELECTOR-}" > "$OUTPUT_FILE"\nexit "${MAKE_EXIT:-0}"\n')
    make.chmod(0o755)
    env = {key: value for key, value in os.environ.items()
           if key != "GROUP" and not key.startswith("CODETEAM_")}
    env["PATH"] = str(bin_dir) + os.pathsep + env.get("PATH", "")
    env["OUTPUT_FILE"] = str(tmp_path / "environment")
    return env


def test_g7_prints_commands_verbatim_between_markers(commands):
    repo, _, printed = commands
    assert printed == [f"G7: run these commands in {repo}, and only these:",
                       "--- G7 step 1 of 2: tests store (crates/store) ---",
                       "( export GROUP=integration CODETEAM_TEST_GROUP=integration; make --no-print-directory zone-test-one DIR=crates/store CLASS=land", ")",
                       "--- end of G7 step 1 ---",
                       "--- G7 step 2 of 2: rits sync (crates/app/tests/sync) ---",
                       "( export GROUP=integration CODETEAM_TEST_GROUP=integration; export CODETEAM_RIT_SELECTOR=rit_; make --no-print-directory zone-test-one DIR=crates/app/tests/sync CLASS=land CARGO_TEST_ARGS=rit_ SWIFT_TEST_ARGS='--filter rit_'", ")",
                       "--- end of G7 step 2 ---"]


@pytest.mark.parametrize("commands", [" # why"], indirect=True)
@pytest.mark.parametrize("shell", ["/bin/zsh", "/bin/bash", "/bin/sh"])
def test_g7_trailing_comment_runs_with_isolated_environment(shell, commands, make_env, tmp_path):
    repo, steps, _ = commands
    leakfile = tmp_path / "leak"
    line = steps["tests store (crates/store)"] + '; printf "%s|%s" "${GROUP-}" "${CODETEAM_TEST_GROUP-}" > ' + shlex.quote(str(leakfile))
    result = subprocess.run([shell, "-c", line], cwd=repo, env=make_env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert Path(make_env["OUTPUT_FILE"]).read_text().splitlines() == ["integration", "integration", ""]
    assert leakfile.read_text() == "|"


@pytest.mark.parametrize("shell", ["/bin/zsh", "/bin/bash", "/bin/sh"])
@pytest.mark.parametrize("step,selector", [("tests store (crates/store)", ""), ("rits sync (crates/app/tests/sync)", "rit_")])
def test_g7_make_receives_integration_environment(shell, step, selector, commands, make_env):
    repo, steps, _ = commands
    subprocess.run([shell, "-c", steps[step]], cwd=repo, env=make_env, check=True)
    assert Path(make_env["OUTPUT_FILE"]).read_text().splitlines() == ["integration", "integration", selector]


@pytest.mark.parametrize("shell", ["/bin/zsh", "/bin/bash", "/bin/sh"])
@pytest.mark.parametrize("step", ["tests store (crates/store)", "rits sync (crates/app/tests/sync)"])
def test_g7_environment_does_not_leak_to_caller(shell, step, commands, make_env, tmp_path):
    repo, steps, _ = commands
    leakfile = tmp_path / "leak"
    line = steps[step] + '; printf "%s|%s" "${GROUP-}" "${CODETEAM_TEST_GROUP-}" > ' + shlex.quote(str(leakfile))
    subprocess.run([shell, "-c", line], cwd=repo, env=make_env, check=True)
    assert leakfile.read_text() == "|"


@pytest.mark.parametrize("shell", ["/bin/zsh", "/bin/bash", "/bin/sh"])
def test_g7_command_preserves_failure_status(shell, commands, make_env):
    repo, steps, _ = commands
    make_env["MAKE_EXIT"] = "3"
    result = subprocess.run([shell, "-c", steps["tests store (crates/store)"]], cwd=repo, env=make_env)
    assert result.returncode == 3
