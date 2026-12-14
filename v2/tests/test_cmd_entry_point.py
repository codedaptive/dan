"""codeteam2 exit handling and the interpreter handoff."""
import os
import runpy
import sys
from pathlib import Path

import pytest

from conftest import integration_module
from dan.model.process import Result
from dan.testing.commands import plugin_inputs


def test_plugin_exit_status_reaches_the_shell(tmp_path, monkeypatch):
    from codeteam2 import plugin_main

    manifest = tmp_path / "broken.toml"
    cfg = tmp_path / "cfg"
    ports = plugin_inputs(environ={"HERDR_PLUGIN_CONFIG_DIR": str(cfg),
                                   "HERDR_PLUGIN_STATE_DIR": str(tmp_path / "state"),
                                   "HERDR_SOCKET_PATH": str(tmp_path / "sessions/codeteam/herdr.sock")})
    ports.files.ensure_folder(cfg)
    ports.files.write_text(manifest, 'product = "alpha"\n')
    ports.files.write_text(cfg / "teams.toml", f'[[team]]\nmanifest = "{manifest}"\nautostart = true\n')

    def up(request):
        assert request.argv[2:] == ("up", str(manifest), "--resume", "--if-was-up")
        data = ports.files.read_manifest(request.argv[3])
        return 0, Result(int(not {"repo", "base"} <= data.keys()))

    ports.proc.programs[ports.python] = up
    monkeypatch.setattr(plugin_main, "plugin_ports", lambda command: ports)
    exe = Path(__file__).resolve().parents[1] / "bin/codeteam2"
    monkeypatch.setattr(sys, "argv", [str(exe), "plugin", "startup"])
    monkeypatch.setattr(sys, "path", sys.path.copy())
    with pytest.raises(SystemExit) as exit_status:
        runpy.run_path(str(exe), run_name="__main__")
    assert exit_status.value.code == 1
    assert len(ports.proc.processes) == 1


@integration_module
def test_runs_as_codeteam2_under_an_old_python():
    """With macOS's python3 (3.9) first on PATH, codeteam2 must re-run itself under a current Python,
    not end up running v1 (restart test, 2026-10-26)."""
    import subprocess
    old = "/usr/bin/python3"
    if not Path(old).exists() or subprocess.run([old, "-c", "import sys; sys.exit(sys.version_info >= (3, 11))"]).returncode:
        pytest.skip("no pre-3.11 python3 at /usr/bin")
    exe = Path(__file__).resolve().parent.parent / "bin" / "codeteam2"
    r = subprocess.run([str(exe), "--help"], capture_output=True, text=True,
                       env=dict(os.environ, PATH="/usr/bin:/bin:/usr/sbin:/sbin"))
    assert "usage: codeteam2" in r.stdout + r.stderr
