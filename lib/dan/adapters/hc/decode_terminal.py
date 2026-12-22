from dan.adapters.hc.decode_status import decode_status
from dan.model.terminal import Terminal


def decode_terminal(record: dict) -> Terminal:
    return Terminal(
        record["address"], record.get("name"), record["cwd"], tuple(record["argv"]),
        record["labels"], record["state"],
        status=decode_status(record.get("status"), record.get("records")),
        turn=record.get("turn", 0), exit_code=record.get("exit_code"),
        reason=record.get("reason"), pid=record.get("pid"),
    )
