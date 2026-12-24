from collections.abc import Iterable
from pathlib import Path


def folder_bytes(files, folders: Iterable[str | Path]) -> dict[str, int]:
    totals = {}
    for folder in folders:
        total = 0
        for where, _, names in files.walk(folder):
            for name in names:
                try:
                    total += files.info(Path(where) / name, follow=False).size
                except OSError:
                    continue
        totals[str(folder)] = total
    return totals
