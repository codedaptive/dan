"""Cache: what the deck keeps between refreshes, and the _Kept dict that lets it prune unused keys."""

# A session that exited stays listed as "recently ended" for an hour.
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
        self.clock = 0.0            # the `now` of the refresh in progress: when a _Kept key was last used
        # follow is never pruned: its totals (compactions, every session's last status-line record) cover the
        # log since the deck first read it, and a rebuild reads only the last TAIL bytes, so a dropped entry
        # would come back as a smaller, partial count. It holds a few numbers per transcript and one record per
        # session id per status-line log.
        self.follow = {}            # (kind, path) -> offset of the next unread byte, "partial", the reader's totals
        self.transcripts = _Kept(self)       # path -> ((inode, mtime_ns, size), _transcript_info's dict, window)
        self.subagents = _Kept(self)         # agent jsonl -> ((inode, mtime_ns, size), last_state, tokens, window)
        self.metas = _Kept(self)             # agent meta.json path -> ((mtime_ns, size), parsed object)
        self.listings = _Kept(self)          # subagents folder -> (folder mtime_ns, its agent-*.meta.json names)
        self.teams = _Kept(self)             # manifest path -> {"mtime", "v1", "t2", "sessions"}
        self.mail = _Kept(self)              # messages.db path -> (db/wal/minute key, value, window/waiting row indexes)
        self.states = _Kept(self)            # state.json or disk.json path -> ((mtime_ns, size), read_state's value)
        self.runs = _Kept(self)              # source key -> (time of its last run, its value)
        self.transcript_paths = _Kept(self)  # session id -> its transcript path
        self.worktree_roots = _Kept(self)    # session folder -> its worktree root
        self.procs = None           # (the ps dict matched, the watched worktrees, worktree -> build pids)
        self.proc_matches = {}      # (pid, args) -> None (names no build tool) or {worktree: build_procs matches}

    def prune(self, now):
        """Drop every _Kept entry unused for RECENT_END_S: a session that ended within the hour is still listed,
        so its entries are used each refresh until then, and one older than that is read afresh if it is listed
        again. Every source's interval is far shorter than an hour, so a dropped run is one that would run again
        anyway. proc_matches is rebuilt from each ps run, so it holds only live processes."""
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
