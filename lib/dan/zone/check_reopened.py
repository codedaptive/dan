"""Whether Ting came back to an index after its project was removed."""
from dan.zone.check_open_files import check_open_files
from dan.zone.check_writer_record import UNREADABLE, check_writer_record


def check_reopened(index, files, ports) -> str | None:
    """Why the listed files must stay, or None with no live writer and no open handle."""
    record = check_writer_record(index, ports)
    if record == UNREADABLE:
        return f"cannot tell whether {index} was reopened ({index / 'writer.pid'} cannot be read); nothing removed"
    if record and ports.proc.pid_alive(record[0]):
        return f"{index} was reopened (writer pid {record[0]}); nothing removed"
    pids, doubt = check_open_files(files, ports)
    if pids:
        return f"{index} was reopened (pids {pids}); nothing removed"
    return f"cannot tell whether {index} was reopened ({doubt}); nothing removed" if doubt else None
