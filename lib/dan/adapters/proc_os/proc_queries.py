"""ProcAdapter's process group, parent and folder answers over the platform queries, gated by liveness."""


class ProcQueries:
    def pgid(self, pid):
        if type(pid) is not int or pid <= 0:
            return None
        return self._queries.pgid(pid) if self._windows or self.pid_alive(pid) else None

    def parent(self, pid):
        return self._queries.parent(pid) if self.pid_alive(pid) else None

    def cwds(self):
        return {pid: cwd for pid, cwd in self._queries.cwds().items() if cwd is not None or self.pid_alive(pid)}
