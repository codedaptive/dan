import json

from dan.adapters.hc.decode_event import decode_event
from dan.model.terminal_event import TerminalEvent


def decode_lines(buffer: bytes, machine: str | None) -> tuple[list[TerminalEvent], bytes]:
    *lines, tail = buffer.split(b"\n")
    events = []
    for line in lines:
        message = json.loads(line)
        if message["method"] not in ("event", "missed"):
            continue
        event = decode_event(message)
        if machine and event.terminal and not event.terminal.startswith(f"{machine}/"):
            continue
        events.append(event)
    return events, tail
