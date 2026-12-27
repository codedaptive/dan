import errno
import json
from pathlib import Path

from dan.ports.files import Files


class CodexMcpRecord:
    def __init__(self, files: Files, home: Path) -> None:
        self._files = files
        self._path = home / "dan-mcp-servers.json"

    def names(self) -> list[str]:
        try:
            return json.loads(self._files.read_text(self._path))
        except OSError as error:
            if error.errno != errno.ENOENT:
                raise
            return []

    def write(self, names: list[str]) -> None:
        self._files.write_atomic(self._path, json.dumps(names))
