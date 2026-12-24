# codechi:test zit
"""Home-relative paths in commands, receipts and queued environments."""
import json
from pathlib import Path

import pytest
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.testing.zone import fake_tree
from dan.zone.cmd_job_submit import cmd_job_submit
from dan.zone.cmd_test_run import cmd_test
from dan.zone.cmd_warm import cmd_warm
from dan.zone.ports import zone_environment


def test_manifest_from_home(checkout, tmp_path):
    repo = checkout
    home = tmp_path / "home"
    fake_tree(repo.files, home, {"team.toml": '[land]\njin = 2\nroot_files = ["jin.toml"]\n'})
    p = repo.ports
    p.env.update({"HOME": str(home), env_name("CODETEAM_MANIFEST"): "~/team.toml", env_name("CODETEAM_ZONE"): "pkg"})
    result = repo.run(cmd_test, "--key", "one pkg", "--scope", "pkg", "--", "true")
    assert "ccjin prove --level zut" in result.stdout, result.stderr
    assert result.returncode == 0
    assert not repo.files.exists(repo.root / "~")


def test_queue_from_home(checkout, tmp_path):
    p = checkout.ports
    home = tmp_path / "home"
    p.files.ensure_folder(home)
    p.env.update({
        "HOME": str(home),
        env_name("CODETEAM_QUEUE_DIR"): "~/q",
        env_name("CODETEAM_BUILDQ_LAUNCH"): "/nonexistent",
        "ZONE_CHECK": "0",
    })
    p.proc.programs["true"] = lambda call: (0, Result(0))
    result = checkout.run(cmd_job_submit, "--class", "dev", "--", "true")
    assert any(name.endswith(".json") for name in p.files.list_folder(home / "q")), result.stdout + result.stderr
    assert not p.files.exists(checkout.root / "~")


def test_warm_from_exchange_home(checkout, tmp_path):
    p = checkout.ports
    home = tmp_path / "home"
    fake_tree(p.files, home, {"ex/target/debug/artifact": "exchange build\n"})
    p.env.update({"HOME": str(home), env_name("CODETEAM_EXCHANGE"): "~/ex"})

    def clone(call):
        assert call.argv[1:3] == ("-c", "-R")
        source, dest = map(Path, call.argv[-2:])
        assert source == home / "ex/target"
        p.files.ensure_folder(dest / "debug")
        p.files.copy_metadata_and_bytes(source / "debug/artifact", dest / "debug/artifact")
        return 0, Result(0)

    p.proc.programs["cp"] = clone
    p.proc.programs["tmutil"] = lambda call: (0, Result(0))
    result = checkout.run(cmd_warm, "--from", str(tmp_path / "missing"), "--target", "target")
    assert p.files.info(checkout.root / "target/debug/artifact").is_file, result.stdout + result.stderr
    assert checkout.read("target/debug/artifact") == "exchange build\n"
    assert not p.files.exists(checkout.root / "~")


def test_record_hash_tracks_home_pin(checkout, tmp_path):
    p = checkout.ports
    home = tmp_path / "home"
    pin = str(home / "pin")
    p.files.ensure_folder(pin)
    p.env.update(HOME=str(home), ZONE_KEY_DIRS="~/pin", ZONE_CHECK="0")
    p.git.init(pin)
    p.proc.programs["true"] = lambda call: (0, Result(0))
    p.git.commit(pin, "first", allow_empty=True)
    first = checkout.run(cmd_test, "--", "true")
    assert first.returncode == 0, first.stdout + first.stderr
    first_hash = json.loads(checkout.read(".test-record.json"))["hash"]
    p.git.commit(pin, "second", allow_empty=True)
    second = checkout.run(cmd_test, "--", "true")
    assert second.returncode == 0, second.stdout + second.stderr
    assert json.loads(checkout.read(".test-record.json"))["hash"] != first_hash
    assert not p.files.exists(checkout.root / "~")


@pytest.mark.parametrize("name,relative", [
    (env_name("CODETEAM_MANIFEST"), "team.toml"),
    (env_name("CODETEAM_QUEUE_DIR"), "q"),
    (env_name("CODETEAM_EXCHANGE"), "ex"),
])
def test_job_environment_expands_home(checkout, tmp_path, name, relative):
    p = checkout.ports
    home = tmp_path / "home"
    p.files.ensure_folder(home)
    p.env.update({"HOME": str(home), env_name("CODETEAM_BUILDQ_LAUNCH"): "/nonexistent", "ZONE_CHECK": "0"})
    p.env[name] = f"~/{relative}"
    p.env = zone_environment(p.env, p.expand)
    p.proc.programs["printenv"] = lambda call: (0, Result(0, (call.env[call.argv[1]] + "\n").encode()))
    result = checkout.run(cmd_job_submit, "--class", "dev", "--", "printenv", name)
    assert str(home / relative) in result.stdout.splitlines(), result.stdout + result.stderr
    assert not p.files.exists(checkout.root / "~")


def test_child_paths(checkout):
    from dan.zone.check_command import check_command

    p = checkout.ports
    names = (env_name("CODETEAM_MANIFEST"), env_name("CODETEAM_QUEUE_DIR"), env_name("CODETEAM_EXCHANGE"))
    p.env["HOME"] = str(p.home)
    p.proc.env.update({name: "~/" + name for name in names})
    p.env = zone_environment(p.proc.env, p.expand)
    p.files.ensure_folder(p.home / f"{env_name('CODETEAM_EXCHANGE')}/target/debug")
    calls = []

    def child(call):
        calls.append(call.argv[0])
        assert all(call.env[name] == str(p.home / name) for name in names)
        return 0, Result(0)

    for binary in ("make", "rustc", "cp", "tmutil"):
        p.proc.programs[binary] = child
    for target in (None, "aarch64-apple-darwin"):
        check_command(p.cwd, ".", ".", target, None, ports=p)
    assert cmd_warm(["--from", str(p.home / env_name("CODETEAM_EXCHANGE"))], ports=p) == 0
    assert calls == ["make", "rustc", "cp", "tmutil"]
