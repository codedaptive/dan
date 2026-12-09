#!/opt/homebrew/bin/python3 -u
"""G4 runs integration groups in both ports of a kit."""
import importlib
import os
import shutil
import subprocess
import sys

import pytest

setup = importlib.import_module("land-v55-setup")
pytestmark = [pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
), pytest.mark.skipif(shutil.which("ccwuji") is None, reason="ccwuji is not on PATH")]


def test_zit_runs_swift_and_rust_port_integration_groups(tmp_path):
    cut = setup.cut_request(
        tmp_path,
        {"packages/kits/GeniusLocusKit/Package.swift": "// Swift package\n",
         "packages/kits/GeniusLocusKit/Tests/IntegrationTests/KitTests.swift":
             "import XCTest\nfinal class KitTests: XCTestCase { func testKit() { XCTAssertTrue(true) } }\n",
         "packages/kits/GeniusLocusKit/rust/Cargo.toml": '[package]\nname = "kit"\nversion = "0.1.0"\n',
         "packages/kits/GeniusLocusKit/rust/tests/integration/kit.rs": "#[test]\nfn kit() { assert!(true); }\n"},
        ("Fixture", "fixture@local"),
        '''[land]
history = "ccwuji"
enabled = true
v55 = true
seed_index = false
test = "echo RAN {dir}"
[[lanes]]
name = "GeniusLocusKit"
path = "packages/kits/GeniusLocusKit"
''', "GeniusLocusKit", "bootstrap")
    result = subprocess.run([str(setup.LAND), str(cut.manifest), "zit", "GeniusLocusKit"],
                            cwd=cut.repo, env=cut.env, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "tests GeniusLocusKit (packages/kits/GeniusLocusKit)" in result.stdout, result.stdout
    assert "tests GeniusLocusKit (packages/kits/GeniusLocusKit/rust)" in result.stdout, result.stdout


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
