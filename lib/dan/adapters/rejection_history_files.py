import json
from collections.abc import Callable, Iterator
from pathlib import Path

from dan.model.errors import RejectionHistoryError
from dan.model.files import FilePath
from dan.paths.rejection_history import rejection_history
from dan.ports.files import Files
from dan.promotion.rejection_records import RejectionRecords


class RejectionHistoryFiles(RejectionRecords):
    def __init__(self, files: Files) -> None:
        self._files = files

    def _read(self, path: Path) -> dict:
        return json.loads(self._files.read_text(path)) if self._files.exists(path) else {}

    def _load(self, team_root: FilePath, root: str) -> dict:
        return self._read(rejection_history(team_root, root))

    def _load_all(self, team_root: FilePath) -> Iterator[tuple[str, dict]]:
        records = rejection_history(team_root, "*")
        for path in sorted(self._files.glob(records.parent, records.name)):
            yield path.stem, self._read(path)

    def _update(self, team_root: FilePath, root: str, change: Callable[[dict], bool]) -> bool:
        path = rejection_history(team_root, root)
        self._files.ensure_folder(path.parent)
        lock = path.with_suffix(".lock")
        token = self._files.lock(lock)
        if token is None:
            raise RejectionHistoryError(f"could not lock {lock}")
        try:
            state = self._read(path)
            changed = change(state)
            if changed:
                self._files.write_atomic(path, json.dumps(state) + "\n", durable=True)
            return changed
        finally:
            self._files.unlock(token)
