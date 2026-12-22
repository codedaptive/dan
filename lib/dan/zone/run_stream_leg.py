import signal
from pathlib import Path

from dan.model.errors import ProcessError
from dan.model.files import record_text


def stream_leg(cmd: list[str], root: Path, env: dict[str, str], *, ports) -> tuple[int, list[str]]:
    """Run a test command, echoing its output as it arrives; its exit code and every line it printed."""
    lines = []
    pid = ports.proc.start_job(cmd, cwd=root, env=env)
    try:
        while raw := ports.proc.read_line(pid):
            line = record_text(raw, "replace")
            print(line, end="", flush=True)
            lines.append(line)
    except BaseException:
        try:
            ports.proc.signal(pid, signal.SIGKILL)
        except ProcessError:
            pass
        ports.proc.wait(pid)
        raise
    return ports.proc.wait(pid), lines
