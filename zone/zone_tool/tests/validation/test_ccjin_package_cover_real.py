"""A package-cover check in a sparse jj request after the status wait expires."""
import json
import os
from pathlib import Path

import pytest

from zone_tool.tests.conftest import JJ, ROOT, run, scratch_env, write_tree


def test_job_submit_package_cover_after_status_wait(tmp_path):
    ccjin = Path.home() / ".local/bin/ccjin"
    if not os.access(JJ, os.X_OK) or not os.access(ccjin, os.X_OK):
        pytest.skip("jj and ccjin must be installed")
    repo = tmp_path / "wo/zone/request"
    write_tree(repo, {
        "Cargo.toml": '[workspace]\nmembers = ["crates/snap", "crates/gitio"]\nresolver = "2"\n',
        "crates/gitio/Cargo.toml": '[package]\nname = "gitio"\nversion = "0.1.0"\nedition = "2021"\n',
        "crates/gitio/src/lib.rs": "pub fn one() -> u32 { 1 }\n",
        "crates/snap/Cargo.toml": '[package]\nname = "snap"\nversion = "0.1.0"\nedition = "2021"\n'
                                   '[dependencies]\ngitio = { path = "../gitio" }\n',
        "crates/snap/src/lib.rs": '#[test]\nfn one() { assert_eq!(gitio::one(), 1); }\n',
        "jin.toml": '[[check]]\nid = "snap-unit"\nrun = "cargo test --manifest-path crates/snap/Cargo.toml --lib"\n'
                    'runner = "cargo"\npackage = "snap"\ncovers = "package"\nlevel = "unit"\n',
        "LICENSE": "MIT\n",
    })
    config = tmp_path / "jj-config.toml"
    config.write_text('[user]\nname = "Test"\nemail = "test@example.invalid"\n[ui]\neditor = "false"\n')
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nroot_files = ["jin.toml"]\n[[lanes]]\nname = "zone"\npath = "."\n')
    env = scratch_env(tmp_path)
    # HOME is tmp_path, so cargo and rustup are pointed at the real toolchain.
    env.update(JJ_CONFIG=str(config), XDG_CONFIG_HOME=str(tmp_path / "xdg"), ZONE_CCJIN=str(ccjin),
               CODETEAM_MANIFEST=str(manifest), CODETEAM_ZONE=".", CODETEAM_TEST_GROUP="unit",
               CODETEAM_CCJIN_STATUS_WAIT="0.000001", PYTHONDONTWRITEBYTECODE="1",
               RUSTUP_HOME=os.environ.get("RUSTUP_HOME", str(Path.home() / ".rustup")),
               CARGO_HOME=os.environ.get("CARGO_HOME", str(Path.home() / ".cargo")))
    # Cargo.lock is committed: a cargo run that wrote it would change a covered top-level file during the run.
    for args in (["cargo", "generate-lockfile", "--offline"], ["git", "init", "-q", "-b", "main"], ["git", "add", "."],
                 ["git", "commit", "-qm", "initial"], [JJ, "git", "init", "--colocate"]):
        run(args, repo, env, check=True)
    land = tmp_path / "land/wo/request.json"
    land.parent.mkdir(parents=True)
    land.write_text(json.dumps({"bookmark": "main"}))
    run([JJ, "sparse", "set", "--clear", "--add", "Cargo.toml", "--add", "Cargo.lock", "--add", "crates",
         "--add", "jin.toml"], repo, env, check=True)
    before = run([JJ, "sparse", "list"], repo, env, check=True).stdout
    assert not (repo / "LICENSE").exists()
    result = run([str(ROOT / "bin/zone-tool"), "job", "submit", "--class", "dev", "--wait", "0", "--",
                  "cargo", "test", "--manifest-path", "crates/snap/Cargo.toml", "--lib"], repo, env)
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert "ccjin status did not answer within" in output
    assert run([JJ, "sparse", "list"], repo, env, check=True).stdout == before
