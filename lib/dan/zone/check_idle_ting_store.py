"""Whether an index with no writer record is an idle Ting store."""
from urllib.parse import quote

from dan.model.errors import ProcessError
from dan.zone.check_open_files import check_open_files

TING_TABLES = {"nodes", "edges", "files", "unresolved_refs", "project_metadata", "_storagekit_migrations"}
TABLE_NAMES = "select name from sqlite_master where type='table'"


def check_idle_ting_store(root, index, files, ports) -> str | None:
    """Why the listed files must stay, or None when nothing holds them open and ccting.db has Ting's schema."""
    pids, doubt = check_open_files(files, ports)
    if pids:
        return f"{index} files are open (pids {pids}); nothing removed"
    if doubt:
        return f"cannot tell whether {index} files are open ({doubt}); nothing removed"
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
