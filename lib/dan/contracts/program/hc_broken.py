import json
import socket
import tempfile
import threading
from pathlib import Path

import pytest

from dan.adapters.terminals import SocketTerminals


@pytest.fixture
def hc_broken():
    with tempfile.TemporaryDirectory(dir="/tmp") as folder:
        stops = []

        def make(mode):
            path = Path(folder) / f"core-{len(stops)}.sock"
            core = SocketTerminals(str(path))
            if mode == "dead":
                return core, lambda: None

            server = socket.socket(socket.AF_UNIX)
            server.bind(str(path))
            server.listen()
            server.settimeout(0.1)
            stopped = threading.Event()

            def serve():
                while not stopped.is_set():
                    try:
                        conn, _ = server.accept()
                    except socket.timeout:
                        continue
                    with conn, conn.makefile("rwb") as stream:
                        for line in stream:
                            request = json.loads(line)
                            method = request["method"]
                            if mode == "garbage" or method == "events.subscribe":
                                reply = b"not json\n"
                            else:
                                result = ({"generation": 1} if method == "hello" else
                                          {"version": "0.1.23", "installed_by": None})
                                reply = (json.dumps({"jsonrpc": "2.0", "id": request["id"],
                                                     "result": result}) + "\n").encode()
                            stream.write(reply)
                            stream.flush()

            thread = threading.Thread(target=serve, daemon=True)
            thread.start()

            def stop():
                if stopped.is_set():
                    return
                stopped.set()
                thread.join(timeout=2)
                server.close()
                path.unlink(missing_ok=True)

            stops.append(stop)
            return core, stop

        try:
            yield make
        finally:
            for stop in stops:
                stop()
