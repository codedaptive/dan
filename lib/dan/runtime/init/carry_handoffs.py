from collections.abc import Callable, Mapping
from pathlib import Path

from dan.model.handoff import Handoff
from dan.model.team_memory_error import TeamMemoryError
from dan.ports.files import Files
from dan.ports.team_memory import TeamMemory


def carry_handoffs(
    files: Files,
    open_memory: Callable[[], TeamMemory],
    sources: Mapping[str, Path],
    written_at: str,
    say: Callable[[str], None],
    warn: Callable[[str], None],
    readable: Callable[[str], str | None],
) -> None:
    refused = [
        f"handoff not readable: {seat}: {reason}"
        for seat, source in sources.items()
        if files.exists(source) and (reason := readable(seat)) is not None
    ]
    if refused:
        raise SystemExit("\n".join(refused))
    memory = None
    for seat, source in sources.items():
        if not files.exists(source):
            continue
        if memory is None:
            memory = open_memory()
        try:
            if memory.handoff(seat) is not None:
                continue
            memory.write_handoff(Handoff(seat, written_at, files.read_text(source)))
        except TeamMemoryError as error:
            warn(f"handoff not carried: {seat}: {error}")
            continue
        say(f"handoff carried: {seat}: {source}")
