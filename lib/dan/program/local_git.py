"""Build each host service on first use, scoped to the entry's port bundle."""
from functools import cached_property


class LocalServices:
    cpu_reader = None

    @cached_property
    def files(self):
        from dan.adapters.files import LocalFiles
        return LocalFiles()

    @cached_property
    def clock(self):
        from dan.adapters.clock import SystemClock
        return SystemClock()

    @cached_property
    def proc(self):
        from dan.adapters.proc import ProcAdapter
        return ProcAdapter(cpu_reader=self.cpu_reader, files=self.files, clock=self.clock,
                           home=self.files.expanduser("~"))

    @cached_property
    def launchd(self):
        from dan.adapters.launchd import Launchctl
        return Launchctl(self.proc, self.files, self.clock)


class LocalGit(LocalServices):
    """Commands using the ordinary Git search path share the entry's environment."""
    @cached_property
    def git(self):
        from dan.adapters.git import GitAdapter
        return GitAdapter(self.proc, self.files, env=self.env)
