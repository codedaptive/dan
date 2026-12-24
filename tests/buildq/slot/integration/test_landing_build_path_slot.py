# codechi:test zit
import os
import subprocess
from pathlib import Path

from dan.buildq.slot.client import command
from dan.paths.env_name import env_name


def test_landing_build_path_slot(tmp_path, monkeypatch):
    root = Path(__file__).resolve().parents[4]
    monkeypatch.syspath_prepend(str(root / "bin"))
    from buildq.slot.wiring import LocalSlot

    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    tool = tmp_path / "swift"
    tool.write_text("swift")
    tool.chmod(0o755)
    monkeypatch.chdir(repo)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ.get('PATH', '')}")
    monkeypatch.setenv(env_name("CODETEAM_LANDING"), "1")
    monkeypatch.setenv(env_name("CODETEAM_SLOT_HELD"), "1")
    ports = LocalSlot(root)
    argv = command(ports, "swift", ["build", "--scratch-path", "/s"])
    assert argv[argv.index("--scratch-path") + 1] == str(repo.resolve() / "DerivedData" / "landing-own")
    assert "/s" not in argv
