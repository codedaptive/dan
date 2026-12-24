"""Whether an index with no writer record is an idle Ting store."""
from dan.zone.check_open_files import check_open_files
from dan.zone.check_ting_schema import check_ting_schema


def check_idle_ting_store(root, index, files, ports) -> str | None:
    """Why the listed files must stay, or None when nothing holds them open and ccting.db has Ting's schema."""
    pids, doubt = check_open_files(files, ports)
    if pids:
        return f"{index} files are open (pids {pids}); nothing removed"
    if doubt:
        return f"cannot tell whether {index} files are open ({doubt}); nothing removed"
    return check_ting_schema(root, index, ports)
