"""read_messages: the messages.db summary, read once without a cache."""
import sqlite3
from pathlib import Path
from urllib.parse import quote

from ._summarise_messages import _summarise_messages


def read_messages(db_path, now):
    """The messages.db summary, or None. A WAL database with no -wal file (no writer) opens immutable: a plain
    read-only open would create -shm and -wal files in the team's folder. With a -wal file it opens read-only,
    which sees the writer's recent commits. RUNTIME commands are not counted anywhere."""
    path = Path(db_path)
    if not path.exists():
        return None
    mode = "mode=ro" if Path(f"{path}-wal").exists() else "mode=ro&immutable=1"
    try:
        # The URI is built with urllib.parse: Path.as_uri imports urllib.request, which costs over half a second.
        db = sqlite3.connect(f"file:{quote(str(path.resolve()))}?{mode}", uri=True, timeout=1)
        try:
            return _summarise_messages(db, now)
        finally:
            db.close()
    except sqlite3.Error:
        return None
