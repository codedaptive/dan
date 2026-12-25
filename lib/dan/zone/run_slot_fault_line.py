from dan.zone.run_slot_fault import run_slot_fault


def run_slot_fault_line(rc, text):
    if (line := run_slot_fault(rc, text)) is None:
        return None
    return f"zone-tool: the fallback run got no build slot (codeteam-slot exited {rc}): {line}; it did not run"
