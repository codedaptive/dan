"""Command line, folder, child and text lookups over the FakeProc process table."""
from dan.model.errors import ProcessError


class FakeProcQueries:
    def command(self, pid):
        return " ".join(self.processes[pid].invocation.argv) if self.pid_alive(pid) else None

    def cwd(self, pid):
        return self.processes[pid].invocation.cwd if self.pid_alive(pid) else None

    def pgid(self, pid):
        return self.processes[pid].group if self.pid_alive(pid) else None

    def parent(self, pid):
        return self.processes[pid].parent if self.pid_alive(pid) else None

    def cwds(self):
        found = {pid: self.cwd(pid) for pid in self.processes if self.pid_alive(pid)}
        if not found:
            raise ProcessError("empty process list")
        return found

    def children(self, pid):
        if not self.pid_alive(pid):
            return []
        return [other for other, child in self.processes.items() if child.parent == pid and self.pid_alive(other)]

    def find(self, text):
        return [pid for pid in self.processes if self.pid_alive(pid) and text in self.command(pid)]
