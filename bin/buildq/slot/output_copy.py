import errno
import os
import selectors
import time

import codeteam_hang

DRAIN = 0.5  # seconds to copy what remains once the child exits: a grandchild may hold the pipe open far longer
CHUNK = 65536


def _write_all(fd: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        view = view[os.write(fd, view):]


class OutputCopy:
    """Copies each chunk of the child's streams to fd 1 or 2 as it arrives, telling the watch, and keeps the last
    non-empty line and whether stderr's last byte was a newline."""

    def __init__(self, reads: dict[int, int], watch: codeteam_hang.HangWatch):
        self.sel = selectors.DefaultSelector()
        for fd, out in reads.items():
            self.sel.register(fd, selectors.EVENT_READ, out)
        self.watch = watch
        self.carry = dict.fromkeys(reads, b"")
        self.last: str | None = None
        self.err_at_line_start = True

    def pump(self, timeout: float) -> None:
        for key, _ in self.sel.select(timeout):
            try:
                data = os.read(key.fd, CHUNK)
            except OSError as e:
                if e.errno != errno.EIO:  # a pty reads EIO once the child's side is closed
                    raise
                data = b""
            if not data:
                self.sel.unregister(key.fd)
                os.close(key.fd)
                continue
            self.watch.output(time.monotonic())
            try:
                _write_all(key.data, data)
            except BrokenPipeError:
                # The caller stopped reading: close this stream so the child's next write fails as it would have
                # with the tool exec'd, and keep watching the other.
                self.sel.unregister(key.fd)
                os.close(key.fd)
                continue
            buf = self.carry[key.fd] + data
            lines = [line.strip() for line in buf.decode(errors="replace").splitlines() if line.strip()]
            self.last = lines[-1] if lines else self.last
            self.carry[key.fd] = buf[buf.rfind(b"\n") + 1:][-CHUNK:]
            if key.data == 2:
                self.err_at_line_start = data.endswith(b"\n")

    def drain(self) -> None:
        deadline = time.monotonic() + DRAIN
        while self.sel.get_map() and (left := deadline - time.monotonic()) > 0:
            self.pump(left)
