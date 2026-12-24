from dan.paths.program_name import program_name


def run_slot_fault(rc, text) -> str | None:
    """codeteam-slot's own fault line when rc is one of its fault exits (7, 2, 4) and text carries its line: the last
    line starting with its program name and a colon. None otherwise, so a child's own exit passes through."""
    if rc not in (7, 2, 4):
        return None
    prefix = program_name("codeteam-slot") + ":"
    return next((line for line in reversed(text.splitlines()) if line.startswith(prefix)), None)
