from pathlib import Path

from dan.model.files import FilePath


def ccwko_store(team_root: FilePath) -> Path:
    return Path(team_root) / "ccwko" / "store"
