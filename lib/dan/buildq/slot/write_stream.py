import contextlib
import sys


def write_stream(fd: int, data: bytes) -> None:
    stream = sys.stdout.buffer if fd == 1 else sys.stderr.buffer
    with contextlib.suppress(BrokenPipeError):
        stream.write(data)
        stream.flush()
