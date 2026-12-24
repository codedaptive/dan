from pathlib import Path

from dan.ports.files import is_file


def ssh_file_fed(ctx, cmd: str, stdin: object) -> bool:
    if cmd != "ssh" or not isinstance(stdin, str) or not stdin:
        return False
    if stdin == "/dev/stdin" or stdin.startswith("/dev/fd/"):
        return False
    return is_file(ctx.ports.files, Path(stdin))
