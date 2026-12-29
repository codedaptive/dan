# codechi:test zit
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from uuid import uuid4


def test_type_all_bin_codex(tmp_path):
    root = Path(__file__).resolve().parents[3]
    name = "scratch" + uuid4().hex[:12]
    home = tmp_path / "codeteam"
    teams = home / "teams"
    teams.mkdir(parents=True)
    (home / "bin").mkdir()
    shutil.copyfile(root / "bin/codeteam-type-all", home / "bin/codeteam-type-all")
    team = tmp_path / "work" / "team"
    state = team / "v2"
    state.mkdir(parents=True)
    (teams / f"{name}.toml").write_text(
        f'product = "{name}"\nrepo = "{tmp_path}"\nbase = "main"\n'
        f'worktree_root = "{tmp_path / "work"}"\n'
        f'[v2]\nherdr_session = "{name}"\n'
        '[[assistants]]\nname = "control"\ntier = "design"\nharness = "claude"\n'
        '[[assistants]]\nname = "codex"\ntier = "design"\nharness = "codex"\n'
    )
    (team / "team.json").write_text(json.dumps({"lanes": {}}))
    (state / "up").touch()
    (state / "state.json").write_text(json.dumps({
        key: {"address": address, "started_at": 1, "previous_address": None,
              "reason": "start", "parent": "", "ended_at": ended_at, "exit_code": None}
        for key, address, ended_at in (("orc", "ended", 2), ("control", "control", None),
                                       ("codex", "codex", None))
    }))
    stop = threading.Event()
    with tempfile.TemporaryDirectory(prefix="dan-test-", dir="/tmp") as socket_dir:
        path = Path(socket_dir) / "core.sock"
        with socket.socket(socket.AF_UNIX) as server:
            server.bind(str(path))
            server.listen()
            server.settimeout(0.1)

            def serve():
                while not stop.is_set():
                    try:
                        conn, _ = server.accept()
                    except socket.timeout:
                        continue
                    with conn, conn.makefile("rwb") as stream:
                        for line in stream:
                            request = json.loads(line)
                            method = request["method"]
                            address = request["params"].get("terminal")
                            if method == "hello":
                                result = {"generation": 1}
                            elif method == "server.status":
                                result = {"version": "0.1.23"}
                            elif method == "terminal.get":
                                result = {"address": address, "name": address, "cwd": str(tmp_path),
                                          "argv": [], "labels": {}, "state": "live",
                                          "status": {"state": "idle"}, "turn": 1}
                            elif method == "terminal.read":
                                result = {"text": "────────────────\n❯ \n────────────────\n"}
                            else:
                                result = {"turn": 1}
                            stream.write((json.dumps({"jsonrpc": "2.0", "id": request["id"],
                                                      "result": result}) + "\n").encode())
                            stream.flush()

            thread = threading.Thread(target=serve, daemon=True)
            thread.start()
            try:
                env = {"PATH": os.environ.get("PATH", ""), "HOME": str(tmp_path),
                       "CODETEAM_HOME": str(home), "HC_SOCKET": str(path),
                       "XDG_RUNTIME_DIR": str(tmp_path / "runtime"),
                       "XDG_STATE_HOME": str(tmp_path / "state"),
                       "PYTHONPATH": os.pathsep.join((str(root / "lib"), str(root / "v2"),
                                                      str(root / "v2/tools"), str(root / "scripts")))}
                result = subprocess.run(
                    [sys.executable, str(home / "bin/codeteam-type-all"), "--teams", name,
                     "--dry-run", "/hello"], env=env, cwd=tmp_path, capture_output=True, text=True,
                    timeout=30,
                )
            finally:
                stop.set()
                thread.join(timeout=2)
    assert result.returncode == 0, result.stderr
    assert f"would type into {name}/control" in result.stdout
    assert f"done: 1 session(s); not reached: {name}/codex (idle)" in result.stdout.splitlines()
    assert f"would type into {name}/codex" not in result.stdout
