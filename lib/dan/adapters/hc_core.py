import os
import socket
import subprocess
import time
from collections.abc import Mapping
from pathlib import Path

from dan.adapters.hc.core_env import core_env
from dan.adapters.hc.hc_socket_path import hc_socket_path
from dan.model.errors import TerminalError
from dan.ports.hc_core import HcCore

COMMAND_TIMEOUT_S = 30
ANSWER_TIMEOUT_S = 10
POLL_S = 0.05


def _answers(path: Path) -> bool:
    with socket.socket(socket.AF_UNIX) as sock:
        try:
            sock.connect(str(path))
        except OSError:
            return False
    return True


class HcServer(HcCore):
    def __init__(self, binary: str, environ: Mapping[str, str], seat_env: Mapping[str, str]):
        self._binary, self._environ, self._seat_env = binary, environ, seat_env

    def _route(self, session: str) -> tuple[dict[str, str], Path]:
        env = core_env(session, self._environ, self._seat_env)
        path = hc_socket_path(session, env, Path.home(), os.getuid(), Path.is_dir)
        if path is None:
            raise TerminalError("core_unreachable", "no hc session named")
        return env, path

    def _server(self, command: str, env: dict[str, str]) -> None:
        subprocess.run([self._binary, "server", command], env=env, check=True, capture_output=True,
                       timeout=COMMAND_TIMEOUT_S)

    def ensure(self, session: str) -> bool:
        env, path = self._route(session)
        if _answers(path):
            return False
        self._server("start", env)
        deadline = time.monotonic() + ANSWER_TIMEOUT_S
        while not _answers(path):
            if time.monotonic() >= deadline:
                raise TerminalError("core_unreachable", f"{path}: no answer {ANSWER_TIMEOUT_S} s after server start")
            time.sleep(POLL_S)
        return True

    def stop(self, session: str) -> None:
        env, path = self._route(session)
        if _answers(path):
            self._server("stop", env)
