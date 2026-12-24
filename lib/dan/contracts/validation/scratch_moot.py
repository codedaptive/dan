import shutil
import socket
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from threading import Event, Thread

import pytest

from dan.adapters.moot.call_body import call_body
from dan.adapters.moot.moot_error import MootError
from dan.adapters.moot.moot_headers import MOOT_HEADERS
from dan.adapters.moot.read_answer import read_answer
from dan.adapters.net import HttpNet
from dan.model.errors import NetworkError

from .estate_id_proof import estate_id_proof
from .scratch_env import scratch_env
from .scratch_estate import scratch_estate
from .scratch_home import scratch_home
from .scratch_moot_record import ScratchMoot
from .scratch_observer import scratch_observer
from .scratch_proof import scratch_proof


def _free_port() -> int:
    while True:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
            if port != 4242:
                return port


def _status(url: str) -> dict:
    body = call_body("moot_estate_status", {})
    data = read_answer(HttpNet().post(url, body, timeout=1, headers=MOOT_HEADERS)).get("data")
    if not isinstance(data, dict):
        pytest.fail("Scratch moot status did not return a data object")
    return data


def _ready(server: subprocess.Popen, url: str) -> dict | None:
    deadline = time.monotonic() + 60
    while server.poll() is None and time.monotonic() < deadline:
        try:
            return _status(url)
        except (NetworkError, MootError):
            time.sleep(0.2)
    return None


def _confirmed_server(url: str, data: dict) -> ScratchMoot:
    try:
        confirmed = _status(url).get("estate_id")
    except (NetworkError, MootError) as exc:
        pytest.fail(f"Cannot confirm scratch estate_id: {exc}")
    return ScratchMoot(url, estate_id_proof(data.get("estate_id"), confirmed))


@contextmanager
def scratch_moot(root: Path) -> Iterator[ScratchMoot]:
    if shutil.which("mootx01") is None:
        pytest.fail("mootx01 is not installed")
    root = root.resolve()
    if not root.is_dir():
        pytest.fail(f"Scratch moot root is missing or not a folder: {root}")
    try:
        scratch_home(root).mkdir(exist_ok=True)
    except OSError as exc:
        pytest.fail(f"Cannot create scratch moot home under {root}: {exc}")
    env = scratch_env(root)
    estate, location = scratch_estate(root, env)
    observer = scratch_observer(root, location)
    port = _free_port()
    url = f"http://127.0.0.1:{port}"
    with subprocess.Popen(
        ["mootx01", "serve", "--db", "dan-contract", "--in-memory", "--http", str(port)],
        cwd=scratch_home(root), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE, text=True, errors="replace",
    ) as server:
        lines: list[str] = []
        logged_ready = Event()

        def drain() -> None:
            for line in server.stderr:
                lines.append(line)
                if "mootx01 serve ready" in line:
                    logged_ready.set()

        reader = Thread(target=drain)
        reader.start()
        check_late_stores = None
        try:
            data = _ready(server, url)
            if data is not None:
                logged_ready.wait(timeout=5)
                record = _confirmed_server(url, data)
                check_late_stores = scratch_proof(server.pid, root, estate, observer, port, lines)
                if server.poll() is None:
                    yield record
                    if server.poll() is None:
                        return
        finally:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
            reader.join()
            if check_late_stores is not None:
                check_late_stores()
        pytest.fail("Scratch moot exited or did not answer: " + "".join(lines[-20:]))
