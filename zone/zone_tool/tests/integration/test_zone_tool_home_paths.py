"""Home-relative paths through the zone-tool command line."""
import json
import subprocess

import pytest


def test_manifest_from_home(jin_team, tmp_path):
    repo, env, tool, _, _ = jin_team
    home = tmp_path / "home"
    home.mkdir()
    (home / "team.toml").write_text('[land]\nroot_files = ["jin.toml"]\n')
    env.update(HOME=str(home), CODETEAM_MANIFEST="~/team.toml")
    # The ~ manifest is read (a ccjin team): pkg, which no lane in it names, runs as one command check of the given
    # command. `true` writes nothing: a command that writes into the tree breaks its own check.
    result = tool("test", "--key", "one pkg", "--scope", "pkg", "--", "true")
    assert "ccjin run -- env CODETEAM_CCJIN_INNER=1 PYTHONDONTWRITEBYTECODE=1 true" in result.stdout, \
        result.stdout + result.stderr
    assert result.returncode == 0
    assert not (repo / "~").exists()


def test_queue_from_home(cli_repo, tmp_path):
    repo, env, tool, _ = cli_repo
    home = tmp_path / "home"
    home.mkdir()
    env.update(HOME=str(home), CODETEAM_QUEUE_DIR="~/q", CODETEAM_BUILDQ_LAUNCH="/nonexistent", ZONE_CHECK="0")
    result = tool("job", "submit", "--class", "dev", "--", "true")
    assert list((home / "q").glob("*.json")), result.stdout + result.stderr
    assert not (repo / "~").exists()


def test_warm_from_exchange_home(cli_repo, tmp_path):
    repo, env, tool, _ = cli_repo
    home = tmp_path / "home"
    build = home / "ex" / "target" / "debug"
    build.mkdir(parents=True)
    (build / "artifact").write_text("exchange build\n")
    env.update(HOME=str(home), CODETEAM_EXCHANGE="~/ex")
    result = tool("warm", "--from", str(tmp_path / "missing"), "--target", "target")
    assert (repo / "target/debug/artifact").is_file(), result.stdout + result.stderr
    assert (repo / "target/debug/artifact").read_text() == "exchange build\n"
    assert not (repo / "~").exists()


def test_record_hash_tracks_home_pin(cli_repo, tmp_path):
    repo, env, tool, _ = cli_repo
    home = tmp_path / "home"
    pin = home / "pin"
    pin.mkdir(parents=True)
    env.update(HOME=str(home), ZONE_KEY_DIRS="~/pin", ZONE_CHECK="0")
    for args in (("init", "-q"), ("commit", "--allow-empty", "-qm", "first")):
        subprocess.run(["git", *args], cwd=pin, env=env, check=True, capture_output=True)
    first = tool("test", "--", "true")
    assert first.returncode == 0, first.stdout + first.stderr
    first_hash = json.loads((repo / ".test-record.json").read_text())["hash"]
    subprocess.run(["git", "commit", "--allow-empty", "-qm", "second"], cwd=pin, env=env,
                   check=True, capture_output=True)
    second = tool("test", "--", "true")
    assert second.returncode == 0, second.stdout + second.stderr
    assert json.loads((repo / ".test-record.json").read_text())["hash"] != first_hash
    assert not (repo / "~").exists()


@pytest.mark.parametrize("name,relative", [
    ("CODETEAM_MANIFEST", "team.toml"),
    ("CODETEAM_QUEUE_DIR", "q"),
    ("CODETEAM_EXCHANGE", "ex"),
    ("JJ_CONFIG", "jj.toml"),
])
def test_job_environment_expands_home(cli_repo, tmp_path, name, relative):
    repo, env, tool, _ = cli_repo
    home = tmp_path / "home"
    home.mkdir()
    env.update(HOME=str(home), CODETEAM_BUILDQ_LAUNCH="/nonexistent", ZONE_CHECK="0")
    env[name] = f"~/{relative}"
    result = tool("job", "submit", "--class", "dev", "--", "printenv", name)
    assert str(home / relative) in result.stdout.splitlines(), result.stdout + result.stderr
    assert not (repo / "~").exists()
