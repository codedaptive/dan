"""Command line, folder, child and text lookups over the FakeProc process table."""


class FakeProcQueries:
    def command(self, pid):
        return " ".join(self.processes[pid].invocation.argv) if self.pid_alive(pid) else None

    def cwd(self, pid):
        return self.processes[pid].invocation.cwd if self.pid_alive(pid) else None

    def children(self, pid):
        if not self.pid_alive(pid):
            return []
        return [other for other, child in self.processes.items() if child.parent == pid and self.pid_alive(other)]

    def find(self, text):
        return [pid for pid in self.processes if self.pid_alive(pid) and text in self.command(pid)]
