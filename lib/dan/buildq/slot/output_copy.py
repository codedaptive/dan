from __future__ import annotations

from pathlib import Path

from dan.buildq.slot.relay_streams import STREAMS

DRAIN = 0.5
CHUNK = 65536


class OutputCopy:
    def __init__(self, ports, child: int, watch=None, log: Path | None = None) -> None:
        self.ports, self.child, self.watch = ports, child, watch
        self.log = log
        self.carry = {1: b"", 2: b""}
        self.open = True
        self.last = None
        self.err_at_line_start = True

    def pump(self, timeout: float) -> None:
        self.open, chunks = self.ports.proc.pump(self.child, timeout)
        for stream, data in chunks:
            if self.log is not None:
                self.ports.files.append(self.log, data, mode=0o600)
                self.ports.files.append(self.log.with_suffix(STREAMS[stream]), data, mode=0o600)
            if self.watch is None:
                continue
            self.watch.output(self.ports.clock.monotonic())
            buf = self.carry[stream] + data
            lines = [line.strip() for line in buf.decode(errors="replace").splitlines() if line.strip()]
            self.last = lines[-1] if lines else self.last
            self.carry[stream] = buf[buf.rfind(b"\n") + 1:][-CHUNK:]
            if stream == 2:
                self.err_at_line_start = data.endswith(b"\n")

    def drain(self) -> None:
        deadline = self.ports.clock.monotonic() + DRAIN
        while self.open and (left := deadline - self.ports.clock.monotonic()) > 0:
            self.pump(left)
