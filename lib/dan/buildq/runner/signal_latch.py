from types import FrameType

from dan.model.signal_interrupt import SignalInterrupt


class SignalLatch:
    def __init__(self) -> None:
        self.raising = True
        self.interrupted = False

    def __call__(self, signum: int, frame: FrameType | None) -> None:
        if self.interrupted:
            return
        self.interrupted = True
        if self.raising:
            raise SignalInterrupt(signum)
        raise SystemExit(128 + signum)

    def settle(self) -> None:
        if not self.interrupted:
            self.raising = False
