import os
import shlex
import subprocess
import sys
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("case", ["success-v55", "success-v54", "unknown", "failure", "absent"])
def test_run_land_entries(case, tmp_path, monkeypatch, load_session_module, capfd):
    log = tmp_path / "land.log"
    stub = tmp_path / "land"
    stub.write_text(
        f"#!{sys.executable}\n"
        "import sys\n"
        f"with open({str(log)!r}, 'a') as f: f.write(' '.join(sys.argv[1:]) + '\\n')\n"
        f"case = {case!r}\n"
        "verb = sys.argv[2]\n"
        "if case == 'unknown' and verb == 'ensure-ccwuji':\n"
        "    print(\"invalid choice: 'ensure-ccwuji'\", file=sys.stderr); sys.exit(2)\n"
        "if case == 'failure':\n"
        "    print('land failed', file=sys.stderr); sys.exit(1)\n"
        "print('land output ' + verb)\n"
    )
    stub.chmod(0o755)
    monkeypatch.setenv("CODETEAM_LAND", str(stub))
    t = SimpleNamespace(manifest=tmp_path / "team.toml", m={} if case == "absent" else
                        {"land": {"enabled": True, "v55": case != "success-v54"}})
    host = SimpleNamespace(os=os, shlex=shlex, subprocess=subprocess, sys=sys,
                           land_cmd=lambda t: "land-command manifest")
    host.land_entries = load_session_module("init/land_entries", host).land_entries
    module = load_session_module("init/run_land_entries", host)
    if case == "failure":
        with pytest.raises(SystemExit) as error:
            module.run_land_entries(t)
        assert "land failed" in str(error.value)
        assert "ensure-ccwuji" in str(error.value)
    else:
        result = module.run_land_entries(t)
        assert result == (["land-command manifest ensure-ccwuji"] if case == "unknown" else [])
    verbs = [] if case == "absent" else (
        ["ensure-ccwuji"] if case == "failure" else
        ([] if case == "success-v54" else ["ensure-ccwuji"]) +
        ["install-hook", "alpha-install", "service install"])
    assert (log.read_text().splitlines() if log.exists() else []) == [f"{t.manifest} {v}" for v in verbs]
    if case.startswith("success"):
        assert "land output install-hook" in capfd.readouterr().out
