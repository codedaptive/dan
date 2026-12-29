from collections.abc import Callable, Iterator
from pathlib import Path

from dan.model.files import FilePath
from dan.paths.rejection_history import rejection_history
from dan.promotion.rejection_records import RejectionRecords


class FakeRejectionHistory(RejectionRecords):
    def __init__(self) -> None:
        self._states: dict[Path, dict] = {}

    def _load(self, team_root: FilePath, root: str) -> dict:
        return self._states.get(rejection_history(team_root, root), {})

    def _load_all(self, team_root: FilePath) -> Iterator[tuple[str, dict]]:
        folder = rejection_history(team_root, "*").parent
        for path, state in sorted(self._states.items()):
            if path.parent == folder:
                yield path.stem, state

    def _update(self, team_root: FilePath, root: str, change: Callable[[dict], bool]) -> bool:
        state = self._load(team_root, root)
        changed = change(state)
        if changed:
            self._states[rejection_history(team_root, root)] = state
        return changed
