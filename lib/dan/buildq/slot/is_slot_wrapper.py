from pathlib import Path


def is_slot_wrapper(ports, p: Path) -> bool:
    resolved = ports.files.resolve(p)
    if resolved.name == "codeteam-slot":
        return True
    try:
        return b"codeteam-slot" in ports.files.read_bytes(resolved, limit=4096)
    except OSError:
        return False
