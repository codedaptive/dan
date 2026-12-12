import shlex
import subprocess

import pytest


def _recorder(tmp_path, wuji_request):
    script = tmp_path / "check-args"
    log = tmp_path / "calls"
    script.write_text('#!/bin/sh\n{ printf "<%s>" "$@"; printf "\\n"; } >> "$CHECK_LOG"\n')
    script.chmod(0o755)
    env = {key: value for key, value in wuji_request.env.items()
           if not key.startswith(("ZONE_", "CODETEAM_", "HERDR_")) and key != "GROUP"}
    env.update(ZONE_CHECK_CMD=shlex.quote(str(script)), CHECK_LOG=str(log))
    return env, log


@pytest.mark.parametrize("location,d,expected,suffix", [
    pytest.param("folder", "pkg", "<pkg><--wo><r1>", " pkg --wo r1", id="request"),
    pytest.param("repo", "pkg", "<pkg>", " pkg", id="plain-repo"),
    pytest.param("folder", ".", "<>", "", id="request-no-paths"),
])
def test_check_arguments(wuji_request, tmp_path, root, location, d, expected, suffix):
    env, log = _recorder(tmp_path, wuji_request)
    result = subprocess.run([str(root / "bin/zone-tool"), "check", d],
                            cwd=getattr(wuji_request, location), env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert log.read_text().splitlines() == [expected]
    assert result.stdout.splitlines()[-1] == f"zone-check: clean ({env['ZONE_CHECK_CMD']}{suffix})"


def test_check_after_save(wuji_request, tmp_path, root):
    env, log = _recorder(tmp_path, wuji_request)
    folder = wuji_request.folder
    (folder / "pkg/a.py").write_text("value = 2\n")
    for step, expected_count in [("dirty", 1), ("saved", 2), ("unchanged", 2)]:
        if step == "saved":
            wuji_request.wuji("save", "edit a", cwd=folder)
        result = subprocess.run([str(root / "bin/zone-tool"), "check", "pkg"],
                                cwd=folder, env=env, capture_output=True, text=True)
        assert result.returncode == 0, result.stdout + result.stderr
        assert len(log.read_text().splitlines()) == expected_count
