from pathlib import Path, PureWindowsPath

from dan.model.errors import RejectionHistoryError
from dan.model.files import FilePath


def rejection_history(team_root: FilePath, root: str) -> Path:
    if root in ("", ".", "..") or "/" in root or "\\" in root or PureWindowsPath(root).drive:
        raise RejectionHistoryError(f"invalid rejection history root: {root!r}")
    return Path(team_root) / "rejections" / f"{root}.json"
