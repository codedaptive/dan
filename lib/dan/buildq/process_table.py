from dan.model.errors import ProcessError


def process_table(ports):
    """One listing per decision. A failed sample is unknown, never idle."""
    try:
        result = ports.proc.run(["ps", "-A", "-o", "pid=,ppid=,time="])
        if result.returncode:
            return {}
        return ports.rules.parse_process_table(result.text()) or {}
    except (ValueError, ProcessError):
        return {}
