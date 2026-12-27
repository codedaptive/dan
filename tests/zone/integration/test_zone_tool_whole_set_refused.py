# codechi:test zit
import json
import sys

import pytest
from dan.paths.env_name import env_name
from dan.zone.whole_set_refused import whole_set_refused


@pytest.mark.parametrize("folder,landing,group,target,expected", [
    pytest.param("request", False, "integration", ".", True, id="refused"),
    pytest.param("request", False, "validation", ".", True, id="validation-root"),
    pytest.param("request", True, "integration", ".", False, id="landing"),
    pytest.param("outside", False, "integration", ".", False, id="outside-request"),
    pytest.param("request", False, "unit", ".", False, id="unit"),
    pytest.param("request", False, "unit", "pkg", False, id="unit-folder"),
    pytest.param("request", False, "integration", "pkg", True, id="sub-folder"),
    pytest.param("request", False, "integration", "pkg/test_x.py", False, id="file-target"),
    pytest.param("request", False, "integration", "~/wo/team", True, id="home-root"),
    pytest.param("request", False, "integration", "~/wo/team/pkg", True, id="home-folder"),
    pytest.param("missing", False, "integration", ".", False, id="wo-no-record"),
    pytest.param("outside-record", False, "integration", ".", True, id="request-outside-wo"),
    pytest.param("zone", False, "integration", ".", False, id="wo-zone-record"),
    pytest.param("git-directory", False, "integration", ".", False, id="wo-git-directory"),
])
def test_whole_set_refused(zone_ports, tmp_path, capsys, folder, landing, group, target, expected):
    root = tmp_path / ("lane" if folder in ("outside", "outside-record") else "wo") / "team"
    zone_ports.files.ensure_folder(root / "pkg")
    zone_ports.files.write_atomic(root / "pkg" / "test_x.py", "")
    if folder in ("request", "outside-record", "zone"):
        gitdir = tmp_path / "gitdirs" / "team"
        zone_ports.files.ensure_folder(gitdir)
        zone_ports.files.write_atomic(root / ".git", f"gitdir: {gitdir}\n")
        kind = "zone" if folder == "zone" else "request"
        zone_ports.files.write_atomic(gitdir / "wuji-folder.json", f'{{"kind": "{kind}", "zone": "zonetool"}}')
    if folder == "git-directory":
        zone_ports.files.ensure_folder(root / ".git")
    zone_ports.env.pop(env_name("CODETEAM_LANDING"), None)
    zone_ports.env.pop("GROUP", None)
    zone_ports.env[env_name("CODETEAM_TEST_GROUP")] = group
    zone_ports.env["HOME"] = str(tmp_path)
    if landing:
        zone_ports.env[env_name("CODETEAM_LANDING")] = "1"

    assert whole_set_refused(root, target, ports=zone_ports) is expected
    stderr = capsys.readouterr().err
    if expected:
        assert stderr.startswith("REFUSED:") and len(stderr.splitlines()) == 1
    else:
        assert stderr == ""


@pytest.mark.parametrize("target,variable,group,is_request,record_group,declared,has_main,test_root", [
    pytest.param("tests/integration/test_x.py", "GROUP", "unit", False, "unit", False, False, False, id="python-group-unit"),
    pytest.param("tests/integration/test_x.py", "CODETEAM_TEST_GROUP", "unit", False, "unit", False, False, False, id="python-test-group-unit"),
    pytest.param("crates/x/tests/stamp_tests/some_file.rs", None, None, False, "integration", False, False, False, id="rust-file-unset"),
    pytest.param("crates/x/tests/stamp_tests/some_file.rs", "GROUP", "unit", False, "unit", False, False, False, id="rust-file-unit"),
    pytest.param("crates/x/tests/stamp_tests/main.rs", None, None, False, "integration", True, True, False, id="rust-main-declared"),
    pytest.param("crates/x/tests/stamp_tests/mod.rs", None, None, False, "integration", True, True, False, id="rust-top-mod-declared"),
    pytest.param("crates/x/tests/stamp_tests/some-file.rs", None, None, False, "integration", True, True, False, id="rust-invalid-module-declared"),
    pytest.param("crates/x/tests/stamp_tests/some_file.rs", None, None, False, "integration", True, False, False, id="rust-no-root-declared"),
    pytest.param("crates/x/tests/stamp_tests/some_file.rs", "GROUP", "unit", False, "unit", True, True, False, id="rust-module-declared-unit"),
    pytest.param("crates/x/tests/stamp_tests/some_file.rs", None, None, False, "integration", True, True, True, id="rust-test-root-declared"),
    pytest.param("crates/x/tests", None, None, True, None, False, False, False, id="rust-tests-request"),
    pytest.param("crates/x/tests/stamp_tests", None, None, True, None, False, False, False, id="rust-target-request"),
    pytest.param("tests/integration", "GROUP", "integration", True, None, False, False, False, id="root-cargo-python-integration-request"),
    pytest.param("tests/integration", None, None, True, None, False, False, False, id="python-folder-request-unset"),
])
def test_dir_group_refusal(real_zone, target, variable, group, is_request, record_group, declared, has_main, test_root):
    repo, env, run = real_zone
    if declared:
        env[env_name("CODETEAM_TEST_ONE_RUST_MODULES")] = "1"
    if variable:
        env[variable] = group
    if is_request:
        gitdir = (repo / ".git").read_text().strip().removeprefix("gitdir: ")
        (repo / gitdir / "wuji-folder.json").write_text('{"kind":"request"}')
    (repo / "tests/integration").mkdir(parents=True)
    (repo / "tests/integration/test_x.py").write_text("def test_x(): pass\n")
    (repo / "Makefile").write_text("test-one:\n\t@true\n")
    if target == "tests/integration":
        (repo / "Cargo.toml").write_text('[package]\nname = "x"\nversion = "0.1.0"\n')
        (repo / "tests/unit").mkdir(parents=True)
        (repo / "tests/unit/test_y.py").write_text("def test_y(): pass\n")
    else:
        (repo / "crates/x/tests/stamp_tests").mkdir(parents=True)
        manifest = '[package]\nname = "x"\nversion = "0.1.0"\n'
        if test_root:
            manifest += '\n[[test]]\nname = "stamp_tests_file"\npath = "tests/stamp_tests/some_file.rs"\n'
        (repo / "crates/x/Cargo.toml").write_text(manifest)
        (repo / "crates/x/tests/stamp_tests/some_file.rs").write_text("fn sample() {}\n")
        if has_main:
            (repo / "crates/x/tests/stamp_tests/main.rs").write_text("fn main() {}\n")
        if target.endswith(("some-file.rs", "/mod.rs")):
            (repo / target).write_text("fn sample() {}\n")
    program = "from pathlib import Path; Path('started').write_text('yes'); print('1 passed in 0.01s')"
    result = run("test", "--scope", target, "--", sys.executable, "-c", program)
    assert result.returncode == 5, result.stdout + result.stderr
    reasons = [line for line in result.stderr.splitlines() if line.startswith("REFUSED:")]
    assert reasons, result.stderr
    assert not (repo / "started").exists()
    records = list(repo.glob(".test-record*.json"))
    if record_group is None:
        assert not records
    else:
        assert len(records) == 1
        record = json.loads(records[0].read_text())
        assert record["result"] == "REFUSED"
        assert record["reason"] == reasons[0]
        assert record["group"] == record_group
