from dan.ports.hc_core import HcCore


class FakeHcCore(HcCore):
    def __init__(self) -> None:
        self.running: set[str] = set()

    def ensure(self, session: str) -> bool:
        absent = session not in self.running
        self.running.add(session)
        return absent

    def stop(self, session: str) -> None:
        self.running.discard(session)
