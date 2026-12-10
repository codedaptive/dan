"""Each init entry (ensure-ccwuji, install-hook, alpha-install, service install) is run twice on a throwaway team.

The second run prints `<step>: already done` and changes nothing: the marker, attributes file, land-check or plists
are the same bytes with the same mtime, and for service install launchctl sees no bootout or bootstrap."""
import importlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")


@pytest.fixture
def team(tmp_path):
    repo, home, stubs = (tmp_path / name for name in ("repo", "home", "bin"))
    for path in (repo, home, stubs):
        path.mkdir()
    (home / "Library" / "LaunchAgents").mkdir(parents=True)
    (stubs / "tmutil").write_text("#!/bin/sh\nexit 0\n")
    (stubs / "tmutil").chmod(0o755)
    if ccwuji := shutil.which("ccwuji"):
        (home / ".local" / "bin").mkdir(parents=True)
        (home / ".local" / "bin" / "ccwuji").symlink_to(ccwuji)
    env = setup.isolated_env(home)
    env.update(PATH=f"{stubs}{os.pathsep}{env.get('PATH', os.defpath)}",
               XDG_CONFIG_HOME=str(home / ".config"), GIT_TERMINAL_PROMPT="0")
    for args in (("init", "-q", "-b", "main"), ("config", "user.name", "test"),
                 ("config", "user.email", "test@example.invalid"),
                 ("config", "commit.gpgSign", "false"), ("commit", "--allow-empty", "-qm", "seed"),
                 ("branch", "integration")):
        setup.run_ok(["git", *args], repo, env)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f"repo = {json.dumps(str(repo))}\n"
                        f"worktree_root = {json.dumps(str(tmp_path / 'team'))}\n"
                        '[land]\nv55 = true\n')
    return SimpleNamespace(repo=repo, home=home, stubs=stubs, env=env, manifest=manifest,
                           land=tmp_path / "team" / "land", root=tmp_path)


def invoke(team, *args):
    return subprocess.run([str(setup.LAND), str(team.manifest), *args], cwd=team.repo,
                          env=team.env, capture_output=True, text=True)


def snapshot(path):
    return path.read_bytes(), path.stat().st_mtime_ns


def test_ensure_ccwuji_once(team):
    if shutil.which("ccwuji") is None:
        pytest.skip("ccwuji is not installed")
    first = invoke(team, "ensure-ccwuji")
    assert first.returncode == 0, first.stderr
    assert first.stdout != "ensure-ccwuji: already done\n"
    marker = team.land / "ccwuji-setup.json"
    before = snapshot(marker)
    second = invoke(team, "ensure-ccwuji")
    assert second.returncode == 0, second.stderr
    assert second.stdout == "ensure-ccwuji: already done\n"
    assert snapshot(marker) == before


def test_install_hook_once(team):
    for key, value in (("event", "reference-transaction"), ("command", "true")):
        setup.git(team.repo, "config", "--local", f"hook.codeteam-land.{key}", value, env=team.env)
    first = invoke(team, "install-hook")
    assert first.returncode == 0, first.stderr
    assert first.stdout != "install-hook: already done\n"
    for key in ("event", "command"):
        assert setup.git(team.repo, "config", "--local", "--get", f"hook.codeteam-land.{key}",
                         check=False, env=team.env).returncode == 1
    attrs = team.repo / ".git" / "info" / "attributes"
    before = snapshot(attrs)
    second = invoke(team, "install-hook")
    assert second.returncode == 0, second.stderr
    assert second.stdout == "install-hook: already done\n"
    assert snapshot(attrs) == before


def test_alpha_install_once(team):
    first = invoke(team, "alpha-install")
    assert first.returncode == 0, first.stderr
    assert first.stdout != "alpha-install: already done\n"
    check = team.land / "validate" / ".git" / "land-check"
    before = snapshot(check)
    second = invoke(team, "alpha-install")
    assert second.returncode == 0, second.stderr
    assert second.stdout == "alpha-install: already done\n"
    assert snapshot(check) == before


def test_service_install_once(team):
    state = team.root / "launch-state"
    state.mkdir()
    log = team.root / "launchctl.log"
    team.env.update(LAUNCH_STATE=str(state), LAUNCH_LOG=str(log))
    launchctl = team.stubs / "launchctl"
    launchctl.write_text('''#!/bin/sh
printf '%s\\n' "$*" >> "$LAUNCH_LOG"
case "$1" in
  bootout) label=${2##*/}; rm -f "$LAUNCH_STATE/$label"; exit 0 ;;
  bootstrap) label=${3##*/}; label=${label%.plist}; touch "$LAUNCH_STATE/$label"; exit 0 ;;
  print) label=${2##*/}; if [ -f "$LAUNCH_STATE/$label" ]; then echo 'state = running'; exit 0; fi; exit 113 ;;
esac
exit 1
''')
    launchctl.chmod(0o755)
    first = invoke(team, "service", "install")
    assert first.returncode == 0, first.stderr
    assert first.stdout != "service install: already done\n"
    plists = sorted((team.home / "Library" / "LaunchAgents").glob("*.plist"))
    assert len(plists) == 3
    first_log = log.read_text().splitlines()
    bootstraps = [line for line in first_log if line.startswith("bootstrap ")]
    assert len(bootstraps) == 3
    assert {Path(line.split()[-1]).name for line in bootstraps} == {p.name for p in plists}
    before = {p: snapshot(p) for p in plists}
    second = invoke(team, "service", "install")
    assert second.returncode == 0, second.stderr
    assert second.stdout == "service install: already done\n"
    second_log = log.read_text().splitlines()[len(first_log):]
    assert not any(line.startswith(("bootout ", "bootstrap ")) for line in second_log)
    assert {p: snapshot(p) for p in plists} == before
