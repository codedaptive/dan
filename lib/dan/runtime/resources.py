"""Common operations over a session's injected file and clock ports."""

from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from dan.ports.session import RuntimePorts


class Resources:
    def __init__(self, ports: RuntimePorts):
        self.ports = ports

    def expand(self, path):
        return Path(self.ports.files.expanduser(str(path), strict=True))

    def home(self):
        return self.expand("~")

    def local_now(self):
        return datetime.fromtimestamp(self.ports.clock.now())

    def children(self, directory):
        return (directory / name for name in self.ports.files.list_folder(directory))

    @contextmanager
    def locked(self, path, *, truncate=False):
        files = self.ports.files
        token = files.lock(path, mode=0o666, truncate=truncate)
        try:
            yield token
        finally:
            files.unlock(token)
