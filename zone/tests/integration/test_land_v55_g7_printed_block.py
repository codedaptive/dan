"""Printed G7 blocks can be copied into a shell without changing the command."""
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
loader = importlib.machinery.SourceFileLoader("cl_g7_printed_block", str(ROOT / "bin/codeteam-land"))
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
def printed_block(tmp_path, capsys, request):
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
    manifest.write_text(f"""repo = "{repo}"
worktree_root = "{tmp_path / 'team'}"
[land]
enabled = true
v55 = true
check = ""
test = '''make --no-print-directory zone-test-one DIR={{dir}} CLASS={{cls}}{request.param}'''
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
""")
    with patch.dict(os.environ, isolated_env(home), clear=True):
        team = cl.Team(manifest, create=True)
        cl.g7_commands(team, repo, "base", ["crates/store/src/schema/nodes.rs"])
    return repo, capsys.readouterr().out.splitlines()


@pytest.fixture
def make_env(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    make = bin_dir / "make"
    make.write_text('#!/bin/sh\ncat > "$BODY_FILE"\nprintf "%s\\n" "${GROUP-}" "${CODETEAM_TEST_GROUP-}" > "$ENV_FILE"\n')
    make.chmod(0o755)
    env = isolated_env(tmp_path)
    env.update(PATH=str(bin_dir) + os.pathsep + env.get("PATH", ""),
               BODY_FILE=str(tmp_path / "body"), ENV_FILE=str(tmp_path / "environment"))
    return env


def cut_block(printed):
    start = "--- G7 step 1 of 2: tests store (crates/store) ---"
    end = "--- end of G7 step 1 ---"
    assert start in printed, f"G7 block start marker not found: {start}"
    assert end in printed, f"G7 block end marker not found: {end}"
    assert printed.index(start) < printed.index(end), "G7 block markers are out of order"
    return "\n".join(printed[printed.index(start) + 1:printed.index(end)])


@pytest.mark.parametrize("shell", ["/bin/sh", "/bin/bash", "/bin/zsh"])
@pytest.mark.parametrize("printed_block", [" <<'EOF'\nfirst line\n  indented line\nliteral $X\nEOF"], indirect=True)
def test_printed_heredoc_block_runs_verbatim(shell, printed_block, make_env):
    repo, printed = printed_block
    result = subprocess.run([shell, "-c", cut_block(printed)], cwd=repo, env=make_env,
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert Path(make_env["BODY_FILE"]).read_text() == "first line\n  indented line\nliteral $X\n"
    assert Path(make_env["ENV_FILE"]).read_text() == "integration\nintegration\n"


@pytest.mark.parametrize("shell", ["/bin/sh", "/bin/bash", "/bin/zsh"])
@pytest.mark.parametrize("printed_block", [" # why"], indirect=True)
def test_printed_trailing_comment_block_runs_without_environment_leak(shell, printed_block, make_env, tmp_path):
    repo, printed = printed_block
    leak = tmp_path / "leak"
    command = cut_block(printed) + '; printf "%s|%s" "${GROUP-}" "${CODETEAM_TEST_GROUP-}" > ' + shlex.quote(str(leak))
    result = subprocess.run([shell, "-c", command], cwd=repo, env=make_env,
                            input="", capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert Path(make_env["ENV_FILE"]).read_text() == "integration\nintegration\n"
    assert leak.read_text() == "|"
