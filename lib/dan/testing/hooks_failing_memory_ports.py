from types import SimpleNamespace


class FailingMemoryPorts(SimpleNamespace):
    @property
    def team_memory(self):
        raise self.error
