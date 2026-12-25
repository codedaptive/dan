import json
import os
import signal
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from uuid import uuid4
import pytest
from dan.adapters.terminals import SocketTerminals
from dan.fakes.terminals import FakeTerminals
from dan.model.terminal_core import TerminalCore


@pytest.fixture(scope="module")
def hc_live():
    binary = shutil.which("hc") or str(Path.home() / ".local/bin/hc")
    if not Path(binary).is_file():
        pytest.fail(f"hc binary absent: {binary}")
    root = Path(tempfile.mkdtemp(dir="/tmp"))
    env = {key: os.environ.get(key, "") for key in ("USER", "LOGNAME", "LANG", "TMPDIR", "HOME")}
    env.update(SHELL="/bin/sh", PATH=f"{Path.home() / '.local/bin'}{os.pathsep}{os.environ.get('PATH', '')}",
               HC_SESSION="dan-" + uuid4().hex[:12])
    for key in ("RUNTIME", "STATE", "CONFIG", "DATA", "CACHE"):
        folder = root / key.lower()
        folder.mkdir()
        env["XDG_RUNTIME_DIR" if key == "RUNTIME" else f"XDG_{key}_HOME"] = str(folder)
    path = root / "runtime" / "herdr-core" / (env["HC_SESSION"] + ".sock")
    try:
        subprocess.run([binary, "server", "start"], env=env, check=True, capture_output=True, timeout=30)
        for _ in range(200):
            if path.exists():
                break
            time.sleep(0.05)
        assert path.exists(), f"hc socket not created: {path}"
        yield path, binary, env
    finally:
        assert env["HC_SESSION"].startswith("dan-")
        assert Path(env["XDG_RUNTIME_DIR"]).is_relative_to(root)
        subprocess.run([binary, "server", "stop"], env=env, check=True, capture_output=True, timeout=30)
        shutil.rmtree(root)


@pytest.fixture
def hc_memory():
    from dan.contracts.program.status_agent import StatusAgent

    agents = {}

    def on_input(address, text):
        code = agents[address].feed(text.encode("utf-8"))
        if code is not None:
            core.exit(address, code)

    def on_start(address, argv, env):
        agents[address] = StatusAgent(
            env,
            lambda state, kind: core.report(address, state, kind=kind, app="dan-test"),
            lambda text: core.write(address, text + "\n"),
        )
        core.write(address, "ready " + env.get("DAN_CONTRACT", "") + "\n")
        if len(argv) > 2:
            agents[address].prompt(argv[-1])

    core = FakeTerminals(on_input=on_input, on_start=on_start)
    return core


@pytest.fixture(params=["memory", "hc"])
def hc_core(request, hc_memory):
    if request.param == "memory":
        return hc_memory
    return SocketTerminals(str(request.getfixturevalue("hc_live")[0]))


@pytest.fixture
def hc_restart(hc_core, request):
    if isinstance(hc_core, FakeTerminals):
        return hc_core.restart
    _, binary, env = request.getfixturevalue("hc_live")
    def restart():
        assert env["HC_SESSION"].startswith("dan-")
        subprocess.run([binary, "server", "stop"], env=env, check=True, capture_output=True, timeout=30)
        subprocess.run([binary, "server", "start"], env=env, check=True, capture_output=True, timeout=30)
        path = request.getfixturevalue("hc_live")[0]
        for _ in range(200):
            if path.exists():
                break
            time.sleep(0.05)
        assert path.exists(), f"hc socket not created: {path}"
    return restart


@pytest.fixture
def hc_spawn(hc_core, tmp_path):
    (scratch := tmp_path / "tmp").mkdir()
    def spawn(name="script", labels=None, env=None, task=None, args=(), seat=None):
        terminal_name = name + "-" + uuid4().hex[:12]
        variables = {"DAN_CONTRACT": "contract-value", "TMPDIR": str(scratch),
                     "CODETEAM_SESSION": terminal_name if seat is None else seat} | (env or {})
        script = Path(__file__).with_name("status_agent.py")
        result = hc_core.run(terminal_name, str(tmp_path), [sys.executable, str(script), *args],
                             labels=labels, env=variables, task=task)
        for _ in range(200):
            if "ready" in hc_core.read(result.address):
                break
            time.sleep(0.05)
        else:
            pytest.fail("scripted agent did not start")
        return result
    return spawn

@pytest.fixture
def hc_lost(hc_core, request, tmp_path):
    name = "lost-" + uuid4().hex[:12]
    if isinstance(hc_core, FakeTerminals):
        return hc_core.run(name, str(tmp_path), ["script"]), hc_core.lose
    _, binary, env = request.getfixturevalue("hc_live")
    subprocess.run([binary, "run", "--bg", "--keep", "--name", name, "/bin/sleep", "120"],
                   env=env, cwd=tmp_path, check=True, capture_output=True, timeout=30)
    def lose(address):
        pid = hc_core.get(address).pid
        assert pid is not None
        os.kill(pid, signal.SIGKILL)
    return hc_core.get(name), lose

@pytest.fixture
def hc_floor(hc_core):
    roots, threads, sockets = [], [], []
    def make(version, generation):
        if isinstance(hc_core, FakeTerminals):
            return FakeTerminals(core=TerminalCore(version, generation))
        root = Path(tempfile.mkdtemp(dir="/tmp"))
        roots.append(root)
        server = socket.socket(socket.AF_UNIX)
        server.bind(str(root / "core.sock"))
        server.listen()
        server.settimeout(0.1)
        sockets.append(server)
        stop = threading.Event()
        def serve():
            while not stop.is_set():
                try:
                    conn, _ = server.accept()
                except socket.timeout:
                    continue
                with conn, conn.makefile("rwb") as stream:
                    for line in stream:
                        request = json.loads(line)
                        result = {"generation": generation} if request["method"] == "hello" else {"version": version, "installed_by": None}
                        stream.write((json.dumps({"jsonrpc": "2.0", "id": request["id"], "result": result}) + "\n").encode())
                        stream.flush()
        thread = threading.Thread(target=serve, daemon=True)
        thread.start()
        threads.append((thread, stop))
        return SocketTerminals(str(root / "core.sock"))
    yield make
    for thread, stop in threads:
        stop.set()
        thread.join(timeout=2)
    for server in sockets:
        server.close()
    for root in roots:
        shutil.rmtree(root)
