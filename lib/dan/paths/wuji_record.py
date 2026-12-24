from pathlib import Path

from dan.model.wuji_record import WujiRecord
from dan.paths.wuji_record_at import wuji_record_at

_GITDIR = "gitdir: "


def wuji_record(files, folder: str | Path) -> WujiRecord | None:
    try:
        line = files.read_text(Path(folder) / ".git").partition("\n")[0].rstrip("\r")
    except (OSError, ValueError):
        return None
    if not line.startswith(_GITDIR):
        return None
    git_dir = Path(folder) / line[len(_GITDIR):]
    record = wuji_record_at(files, git_dir)
    return None if record is None else WujiRecord(git_dir, record)
