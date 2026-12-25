# codechi:test zit
import json
import os
import subprocess
import time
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
    queue = tmp_path / "queue"
    queue.mkdir()
    (queue / "parent.json").write_text(json.dumps({"kind": "slot", "state": "running", "pid": os.getpid(),
                                                   "submitted": time.time()}))
    monkeypatch.setenv(env_name("CODETEAM_QUEUE_DIR"), str(queue))
    monkeypatch.setenv(env_name("CODETEAM_SLOT_TICKET"), "parent")
    monkeypatch.delenv(env_name("CODETEAM_BUILDQ_TICKET"), raising=False)
    ports = LocalSlot(root)
    argv = command(ports, "swift", ["build", "--scratch-path", "/s"])
    assert argv[argv.index("--scratch-path") + 1] == str(repo.resolve() / "DerivedData" / "landing-own")
    assert "/s" not in argv
    assert sorted(path.name for path in queue.iterdir()) == ["parent.json"]
