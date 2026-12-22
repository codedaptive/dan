import shutil
import socket
import subprocess
import time
from collections import deque
from collections.abc import Iterator
from threading import Thread

import pytest

from dan.adapters.moot.call_body import call_body
from dan.adapters.moot.moot_error import MootError
from dan.adapters.moot.moot_headers import MOOT_HEADERS
from dan.adapters.moot.read_answer import read_answer
from dan.adapters.net import HttpNet
from dan.model.errors import NetworkError


def _free_port() -> int:
    while True:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
            if port != 4242:
                return port


def _ready(server: subprocess.Popen, url: str) -> bool:
    deadline = time.monotonic() + 60
    net = HttpNet()
    body = call_body("moot_estate_status", {})
    while server.poll() is None and time.monotonic() < deadline:
        try:
            if read_answer(net.post(url, body, timeout=1, headers=MOOT_HEADERS))["data"]["estate_id"]:
                return True
        except (NetworkError, MootError):
            pass
        time.sleep(0.2)
    return False


@pytest.fixture(scope="module")
def moot_url() -> Iterator[str]:
    if shutil.which("mootx01") is None:
        pytest.skip("mootx01 is not installed")
    port = _free_port()
    url = f"http://127.0.0.1:{port}"
    with subprocess.Popen(
        ["mootx01", "serve", "--db", "dan-contract", "--in-memory", "--http", str(port)],
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    ) as server:
        tail = deque(maxlen=20)
        missing = ""

        def drain() -> None:
            nonlocal missing
            for line in server.stderr:
                tail.append(line)
                if b"is not a registered estate" in line:
                    missing = line.decode(errors="replace").strip()

        reader = Thread(target=drain)
        reader.start()
        try:
            ready = _ready(server, url)
            if ready:
                yield url
                if server.poll() is None:
                    return
            exited_before_answer = not ready and server.poll() is not None
        finally:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
            reader.join()
        if exited_before_answer and missing:
            pytest.skip(f"no dan-contract moot record: {missing}")
        pytest.fail("Scratch moot exited or did not answer: " + b"".join(tail).decode(errors="replace"))
