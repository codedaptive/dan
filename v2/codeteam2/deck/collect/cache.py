"""Cache: what the deck keeps between refreshes, and the _Kept dict that lets it prune unused keys."""

from collections.abc import Callable, Hashable
from concurrent.futures import Future

RECENT_END_S = 3600


class _Kept(dict):
    """A Cache dict that notes the Cache's clock each time a key is read or written, so Cache.prune can drop the
    keys no refresh has used lately."""

    def __init__(self, cache):
        super().__init__()
        self.cache = cache
        self.used = {}

    def __getitem__(self, key):
        self.used[key] = self.cache.clock
        return super().__getitem__(key)

    def __setitem__(self, key, value):
        self.used[key] = self.cache.clock
        super().__setitem__(key, value)

    def __contains__(self, key):
        self.used[key] = self.cache.clock
        return super().__contains__(key)

    def get(self, key, default=None):
        self.used[key] = self.cache.clock
        return super().get(key, default)

    def setdefault(self, key, default=None):
        self.used[key] = self.cache.clock
        return super().setdefault(key, default)

    def prune(self, before):
        for key in [k for k, at in self.used.items() if at < before]:
            del self.used[key]
            self.pop(key, None)


class Cache:
    """What the deck keeps between refreshes so each refresh reads little: byte offsets and running totals of the
    logs it follows, incremental transcript and subagent tail windows, what a changed file last said, Team objects
    per manifest mtime, and each source's last run (Cache.every), which sets its cadence. A fresh Cache reads every
    source once. Tail windows hold complete-line records and state verdicts by byte offset, plus the read offset
    and tail bytes for unfinished lines and the append-only rewrite check."""

    def __init__(self):
        self.clock = 0.0
        self.follow = {}
        self.jobs = {}
        self.transcripts = _Kept(self)
        self.subagents = _Kept(self)
        self.metas = _Kept(self)
        self.listings = _Kept(self)
        self.teams = _Kept(self)
        self.mail = _Kept(self)
        self.states = _Kept(self)
        self.runs = _Kept(self)
        self.transcript_paths = _Kept(self)
        self.worktree_roots = _Kept(self)
        self.procs: tuple[dict, list[str], dict] | None = None
        self.proc_matches: dict[tuple[int, str, str | None], dict[str, bool]] = {}

    def job(self, key: Hashable, submit: Callable[[], Future]) -> Future:
        """Reuse the in-flight job for this key or submit a new one."""
        if key not in self.jobs or self.jobs[key].done():
            self.jobs[key] = submit()
        return self.jobs[key]

    def prune(self, now):
        """Drop every _Kept entry unused for RECENT_END_S: a session that ended within the hour is still listed,
        so its entries are used each refresh until then, and one older than that is read afresh if it is listed
        again. Every source's interval is far shorter than an hour, so a dropped run is one that would run again
        anyway. proc_matches keeps worktree matches by (pid, args, cwd) for the latest tool processes."""
        for kept in vars(self).values():
            if isinstance(kept, _Kept):
                kept.prune(now - RECENT_END_S)

    def due(self, source, now, interval_s):
        """Whether interval_s seconds have passed since source last ran (or it never ran); True counts as a run."""
        last = self.runs.get(source)
        if last and now - last[0] < interval_s:
            return False
        self.runs[source] = (now, None)
        return True

    def every(self, source, now, interval_s, fn):
        """fn()'s value, recomputed at most every interval_s seconds; a run that raises is not recorded."""
        last = self.runs.get(source)
        if not last or now - last[0] >= interval_s:
            last = self.runs[source] = (now, fn())
        return last[1]
