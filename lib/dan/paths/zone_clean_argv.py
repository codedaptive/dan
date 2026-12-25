import os
from pathlib import Path


def zone_clean_argv(folder: str | os.PathLike[str], home: str | os.PathLike[str]) -> list[str]:
    return ["make", "--no-print-directory", "-C", os.fspath(folder), "-f", str(Path(home) / "zone" / "zone.mk"),
            "zone-clean"]
