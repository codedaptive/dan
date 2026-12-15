"""Build the ordinary Git adapter on first use by a hook or build slot."""
from functools import cached_property


class LocalGit:
    @cached_property
    def git(self):
        from dan.adapters.git import GitAdapter
        return GitAdapter(self.proc, self.files, env=self.env)
