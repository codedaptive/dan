# codechi:test rit
"""The standalone sccache shell entry chooses a private temporary directory."""
import subprocess
from pathlib import Path

from dan.paths.env_name import env_name

ROOT = Path(__file__).resolve().parents[2]


def test_sccache_tmpdir(tmp_path):
    stub = tmp_path / "stub"
    stub.write_text('#!/bin/sh\nprintf "%s" "$TMPDIR"\n')
    stub.chmod(0o700)
    script = ROOT / "bin/sccache-wt/sccache"
    for shell, executable, incremental in [([], str(stub), False), ([], "~/stub", False),
                                           (["/bin/dash"], "~/stub", False), ([], str(stub), True)]:
        args = [str(stub), "-C", "incremental=/x"] if incremental else ["--help"]
        caller = tmp_path / "caller"
        result = subprocess.run([*shell, script, *args], capture_output=True, text=True, check=True,
                                env={"PATH": "/usr/bin:/bin", "HOME": str(tmp_path),
                                     "TMPDIR": str(caller), env_name("CODETEAM_SCCACHE_BIN"): executable})
        expected = caller if incremental else tmp_path / "Library/Caches/codeteam-sccache-tmp"
        assert result.stdout == str(expected)
        if not incremental:
            assert expected.is_dir()
