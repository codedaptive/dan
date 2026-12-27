from __future__ import annotations

import json
from collections import OrderedDict
from pathlib import Path

from dan.ports.files import Files


class RecordsCache:
    _LIMIT = 256

    def __init__(self) -> None:
        self._entries: OrderedDict[Path, tuple[tuple[int, int], list[dict]]] = OrderedDict()

    def read(self, files: Files, path: Path) -> list[dict]:
        cached = self._entries.pop(path, None)
        try:
            info = files.info(path)
        except OSError:
            return []
        key = info.size, info.mtime_ns
        if cached is not None and cached[0] == key:
            self._entries[path] = cached
            return cached[1]
        text = files.read_text(path, errors="replace")

        records = []
        for line in text.splitlines():
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if isinstance(record, dict):
                records.append(record)
        self._entries[path] = key, records
        if len(self._entries) > self._LIMIT:
            self._entries.popitem(last=False)
        return records
