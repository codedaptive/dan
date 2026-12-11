#!/opt/homebrew/bin/python3 -u
"""The orc ZIT excludes vendored roots named by zit_skip."""
import importlib
from pathlib import Path
import subprocess
import sys
import tempfile

import pytest

setup = importlib.import_module("land-v55-setup")


@pytest.mark.parametrize(
    ("extra_roots", "expected"),
    [
        pytest.param((), "zit orc: no zone integration tests", id="vendored-only"),
        pytest.param(("app",), "tests orc (app)", id="skip-is-selective"),
    ],
)
def test_orc_zit_skips_vendored_test_roots(extra_roots, expected):
    with tempfile.TemporaryDirectory(prefix="land-zit-skip-") as temporary:
        seeds = {f"{name}/tests/test_vendor.py": "def test_vendor(): pass\n"
                 for name in ("kernel", "kernel-grammars", *extra_roots)}
        cut = setup.cut_request(
            Path(temporary), seeds, ("Fixture", "fixture@local"),
            '[land]\nv55 = true\nseed_index = false\nzit_skip = ["kernel", "kernel-grammars"]\n'
            'test = "echo RAN {dir}"\n',
            "orc", "bootstrap")
        result = subprocess.run([str(setup.LAND), str(cut.manifest), "zit", "orc"],
                                cwd=cut.repo, env=cut.env, capture_output=True, text=True)
        assert result.returncode == 0, result.stdout + result.stderr
        assert expected in result.stdout, result.stdout + result.stderr
        if not extra_roots:
            assert "tests orc (kernel" not in result.stdout, result.stdout
        assert "tests orc (kernel)" not in result.stdout, result.stdout
        assert "tests orc (kernel-grammars)" not in result.stdout, result.stdout


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
