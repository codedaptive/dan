"""Whether an index with no writer record is an idle Ting store."""
from urllib.parse import quote

from dan.model.errors import ProcessError

TING_TABLES = {"nodes", "edges", "files", "unresolved_refs", "project_metadata", "_storagekit_migrations"}
TABLE_NAMES = "select name from sqlite_master where type='table'"


def check_idle_ting_store(root, index, files, ports) -> str | None:
    """Why the listed files must stay, or None when nothing holds them open and ccting.db has Ting's schema."""
    return _held(index, files, ports) or _foreign_schema(root, index, files, ports)


def _held(index, files, ports):
    try:
        result = ports.proc.run(["lsof", "-t", "--", *sorted(map(str, files))], env=ports.env)
    except ProcessError as error:
        return f"cannot tell whether {index} files are open ({error}); nothing removed"
    pids, errors = " ".join(result.text().split()), result.error_text().strip()
    if result.returncode == 1 and not pids and not errors:
        return None
    if result.returncode == 0 and pids:
        return f"{index} files are open (pids {pids}); nothing removed"
    detail = "; ".join(filter(None, (f"lsof exit {result.returncode}", pids and f"pids {pids}", errors)))
    return f"cannot tell whether {index} files are open ({detail}); nothing removed"


def _foreign_schema(root, index, files, ports):
    database = index / "ccting.db"
    if database not in files:
        reason = "ccting.db is not a regular file"
    else:
        reason = _schema_fault(database, ports)
    return reason and f"{index} is not proven Ting's index for {root} ({reason}); nothing removed"


def _schema_fault(database, ports):
    try:
        result = ports.proc.run(["sqlite3", f"file:{quote(str(database))}?mode=ro&immutable=1", TABLE_NAMES],
                                env=ports.env)
    except ProcessError as error:
        return f"ccting.db is not Ting's schema: {error}"
    if result.returncode:
        return f"ccting.db is not Ting's schema: sqlite3 exit {result.returncode}: {result.error_text().strip()}"
    missing = TING_TABLES - set(result.text().splitlines())
    return f"ccting.db is not Ting's schema: no {', '.join(sorted(missing))}" if missing else None
