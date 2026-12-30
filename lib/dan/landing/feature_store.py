"""One JSON file of the local feature stand-ins, read whole and changed under its lock."""
import json
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path

from dan.landing.feature_store_fault import FeatureStoreFault
from dan.landing.shared.records import read_record
from dan.ports.files import Files


class FeatureStore:
    def __init__(self, files: Files, path: Path, lock: Callable[[Path], AbstractContextManager[None]]) -> None:
        self._files = files
        self._path = path
        self._lock = lock

    def read(self, empty: dict) -> dict:
        with self._faults():
            return read_record(self._files, self._path, empty)

    @contextmanager
    def change(self, empty: dict) -> Iterator[dict]:
        with self._faults(), self._lock(self._path.with_suffix(".lock")):
            records = read_record(self._files, self._path, empty)
            before = json.dumps(records)
            yield records
            if json.dumps(records) != before:
                self._files.write_atomic(self._path, json.dumps(records, indent=1) + "\n", durable=True)

    @contextmanager
    def _faults(self) -> Iterator[None]:
        try:
            yield
        except (OSError, ValueError) as error:
            raise FeatureStoreFault(f"feature store {self._path}: {error}") from error
