"""Whether an index's database has Ting's schema."""
from urllib.parse import quote

from dan.model.errors import ProcessError

TING_TABLES = {"nodes", "edges", "files", "unresolved_refs", "project_metadata", "_storagekit_migrations"}
TABLE_NAMES = "select name from sqlite_master where type='table'"


def check_ting_schema(root, index, ports) -> str | None:
    """Why ccting.db is not shown to be Ting's, or None when a read-only read finds Ting's tables."""
    fault = _schema_fault(index / "ccting.db", ports)
    return fault and (f"{index} is not proven Ting's index for {root} (ccting.db is not Ting's schema: {fault}); "
                      "nothing removed")


def _schema_fault(database, ports):
    try:
        result = ports.proc.run(["sqlite3", f"file:{quote(str(database))}?mode=ro&immutable=1", TABLE_NAMES],
                                env=ports.env)
    except ProcessError as error:
        return str(error)
    if result.returncode:
        return f"sqlite3 exit {result.returncode}: {result.error_text().strip()}"
    missing = TING_TABLES - set(result.text().splitlines())
    return f"no {', '.join(sorted(missing))}" if missing else None
