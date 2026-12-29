from pathlib import Path

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles


class CaseAliasFiles(FakeFiles):
    def __init__(self):
        super().__init__(Path("/team"), clock=FakeClock())
        self.payload_io = []

    def resolve(self, path):
        name = Path(path)
        if name.parent == Path("/team/ledger/handoffs") and super().exists(name.parent):
            names = super().list_folder(name.parent)
            if name.name not in names:
                match = next((item for item in names if item.casefold() == name.name.casefold()), None)
                if match is not None:
                    name = name.with_name(match)
        return super().resolve(name)

    def read_bytes(self, path, *, offset=0, limit=None):
        if Path(path).suffix == ".md":
            self.payload_io.append(("read", Path(path)))
        return super().read_bytes(path, offset=offset, limit=limit)

    def write_atomic(self, path, data, *, mode=0o666, durable=False, preserve_mode=False):
        if Path(path).suffix == ".md":
            self.payload_io.append(("write", Path(path)))
        return super().write_atomic(self.resolve(path), data, mode=mode, durable=durable,
                                    preserve_mode=preserve_mode)
