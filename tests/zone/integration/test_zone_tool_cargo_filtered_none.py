# codechi:test zit
"""Tests for cargo's filtered-out run judgment."""

import pytest
from dan.paths.env_name import env_name
from dan.zone.cargo_filtered_none import cargo_filtered_none

TEST = "#[test] fn a() {}\n"
PLAIN = "pub fn host_lock() {}\n"
FILTERED = ["test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 3 filtered out; finished in 0.00s"]
ZERO = ["test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s"]
RAN = ["running 1 test", "test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 2 filtered out; finished in 0.00s"]


@pytest.mark.parametrize(
    "environ,crate,files,scope,lines,expected",
    [
        pytest.param(
            {env_name("CODETEAM_TEST_GROUP"): "integration"}, "crates/c", {"src/lib.rs": PLAIN}, "crates/c", FILTERED,
            None, id="integration-empty-host-lock",
        ),
        pytest.param(
            {env_name("CODETEAM_TEST_GROUP"): "integration"}, "crates/c", {"tests/integration/flow.rs": TEST},
            "crates/c", FILTERED,
            "cargo ran no test: 3 filtered out; crates/c has integration tests (tests/integration/flow.rs)",
            id="integration-target-filtered",
        ),
        pytest.param(
            {env_name("CODETEAM_TEST_GROUP"): "integration"}, "crates/c",
            {"src/lib.rs": "mod integration;\n", "src/integration/mod.rs": TEST}, "crates/c", FILTERED,
            None, id="integration-library-module-filtered",
        ),
        pytest.param(
            {env_name("CODETEAM_TEST_GROUP"): "integration"}, "crates/c", {"tests/integration/support.rs": PLAIN},
            "crates/c", FILTERED,
            "cargo ran no test: 3 filtered out; crates/c has integration tests (tests/integration/support.rs)",
            id="integration-helper",
        ),
        pytest.param(
            {env_name("CODETEAM_TEST_GROUP"): "integration"}, "crates/c", {"tests/integration/flow.rs": TEST},
            "crates/c", ["collected 0 items", "no tests ran in 0.01s"], None, id="pytest-log",
        ),
        pytest.param(
            {env_name("CODETEAM_TEST_GROUP"): "integration"}, "crates/c",
            {"cargo-target/debug/tests/integration/x.rs": TEST, "target/debug/tests/integration/y.rs": TEST},
            "crates/c", FILTERED, None, id="cargo-target-skipped",
        ),
        pytest.param(
            {env_name("CODETEAM_TEST_GROUP"): "integration", env_name("CODETEAM_MANIFEST"): "team.toml"}, "crates/c",
            {"team.toml": '[land]\ntest_globs = ["*/src/integration/*.rs"]\n',
             "src/integration/flows.rs": PLAIN}, "crates/c", FILTERED,
            "cargo ran no test: 3 filtered out; crates/c has integration tests (src/integration/flows.rs)",
            id="integration-team-glob",
        ),
        pytest.param(
            {env_name("CODETEAM_TEST_GROUP"): "validation"}, "crates/c", {"tests/validation/main.rs": TEST},
            "crates/c", FILTERED,
            "cargo ran no test: 3 filtered out; crates/c has validation tests (tests/validation/main.rs)",
            id="validation-target-filtered",
        ),
        pytest.param(
            {env_name("CODETEAM_TEST_GROUP"): "validation"}, "crates/c", {"tests/integration/validation/v.rs": TEST},
            "crates/c", FILTERED,
            "cargo ran no test: 3 filtered out; crates/c has validation tests (tests/integration/validation/v.rs)",
            id="validation-deepest-folder",
        ),
        pytest.param(
            {env_name("CODETEAM_TEST_GROUP"): "validation"}, "crates/c", {"tests/integration/flow.rs": TEST},
            "crates/c", FILTERED, None, id="validation-integration-only",
        ),
        pytest.param(
            {env_name("CODETEAM_TEST_GROUP"): "integration"}, "crates/c", {"tests/flow.rs": TEST}, "crates/c", FILTERED,
            None, id="integration-bare-target-unnamed",
        ),
        pytest.param(
            {env_name("CODETEAM_TEST_GROUP"): "integration"}, ".", {"tests/integration/flow.rs": TEST}, None, FILTERED,
            "cargo ran no test: 3 filtered out; . has integration tests (tests/integration/flow.rs)",
            id="integration-no-scope",
        ),
        pytest.param(
            {env_name("CODETEAM_TEST_GROUP"): "integration"}, ".", {"tests/integration/flow.rs": TEST}, "tests", FILTERED,
            "cargo ran no test: 3 filtered out; . has integration tests (tests/integration/flow.rs)",
            id="integration-root-crate",
        ),
        pytest.param(
            {env_name("CODETEAM_TEST_GROUP"): "integration"}, "crates/c", {"tests/integration/flow.rs": TEST},
            "crates/c", ZERO,
            "cargo ran no test: 0 filtered out; crates/c has integration tests (tests/integration/flow.rs)",
            id="integration-zero-filtered",
        ),
        pytest.param(
            {}, "crates/c", {"src/lib.rs": PLAIN}, "crates/c", FILTERED,
            "cargo ran no test: 3 filtered out", id="unit-default-filtered",
        ),
        pytest.param(
            {}, "crates/c", {"tests/integration/flow.rs": TEST}, "crates/c", ZERO,
            None, id="unit-zero-filtered",
        ),
        pytest.param(
            {env_name("CODETEAM_TEST_GROUP"): "integration", env_name("CODETEAM_RIT_SELECTOR"): "rit_"}, "crates/c",
            {"tests/integration/flow.rs": TEST}, "crates/c", FILTERED, None, id="integration-rit-selector",
        ),
        pytest.param(
            {env_name("CODETEAM_TEST_GROUP"): "integration"}, "crates/c", {"tests/integration/flow.rs": TEST},
            "crates/c", RAN, None, id="integration-test-ran",
        ),
        pytest.param(
            {"GROUP": "integration"}, "crates/c", {"tests/integration/flow.rs": TEST}, "crates/c", FILTERED,
            "cargo ran no test: 3 filtered out; crates/c has integration tests (tests/integration/flow.rs)",
            id="group-env-fallback",
        ),
    ],
)
def test_cargo_filtered_none(zone_ports, tmp_path, environ, crate, files, scope, lines, expected):
    crate_dir = tmp_path / crate
    zone_ports.files.ensure_folder(crate_dir)
    zone_ports.files.write_atomic(crate_dir / "Cargo.toml", '[package]\nname = "c"\nversion = "0.1.0"\n')
    for name, contents in files.items():
        path = crate_dir / name
        zone_ports.files.ensure_folder(path.parent)
        zone_ports.files.write_atomic(path, contents)
    if env_name("CODETEAM_MANIFEST") in environ:
        environ = {**environ, env_name("CODETEAM_MANIFEST"): str(crate_dir / environ[env_name("CODETEAM_MANIFEST")])}

    assert cargo_filtered_none(lines, environ, tmp_path, scope, ports=zone_ports) == expected
