"""_messages: a team's messages.db summary, reused while the database and the minute are unchanged."""
import datetime as dt
import sqlite3
from pathlib import Path
from urllib.parse import quote

from ._local_midnight import _local_midnight
from ._mail_summary import _MailSummary
from ._sig import _sig
from ._summarise_messages import _summarise_messages


def _incremental_messages(path, now, previous):
    if not path.exists():
        return None, None
    mode = "mode=ro" if Path(f"{path}-wal").exists() else "mode=ro&immutable=1"
    try:
        db = sqlite3.connect(f"file:{quote(str(path.resolve()))}?{mode}", uri=True, timeout=1)
        try:
            inode = path.stat().st_ino
            summary = previous if previous and previous.inode == inode else _MailSummary(inode)
            midnight = _local_midnight(now)
            since = dt.datetime.fromtimestamp(min(midnight, now - 86400) - 3 * 3600).strftime("%Y-%m-%dT%H:%M:%S")
            summary.update(db, since, midnight)
            return _summarise_messages(db, now, *summary.counts(now, midnight, since)), summary
        finally:
            db.close()
    except sqlite3.Error:
        return None, None


def _messages(ctx, db_path):
    """Reuse the window/waiting summary while db/WAL stats and the minute are unchanged; recompute as time moves
    the hourly buckets, "today" and the SQL window."""
    sig = (_sig(db_path), _sig(f"{db_path}-wal"), int(ctx.now // 60))
    hit = ctx.cache.mail.get(str(db_path))
    if not hit or hit[0] != sig:
        value, summary = _incremental_messages(Path(db_path), ctx.now, hit[2] if hit else None)
        hit = ctx.cache.mail[str(db_path)] = (sig, value, summary)
    return hit[1]
