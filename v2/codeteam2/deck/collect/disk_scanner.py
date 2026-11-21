"""DiskScanner: the team folders' sizes, measured with du in a background thread."""
import json
import subprocess
import threading
import time

from .parse_du import parse_du
from .read_state import read_state


class DiskScanner:
    """Sizes of the team folders, measured in a background thread, one team at a time, with `nice -n 19 du`.
    roots maps a team name to its root folder (change it between passes to follow the manifests); cache_dir_for(name)
    gives the folder for that team's disk.json (None: no file). A cache file is written only when the folder's
    parent (the team's v2 folder) exists, and only the `deck` folder is created. A pass skips a team whose
    disk.json is younger than interval_s unless a scan was asked for."""

    def __init__(self, roots, interval_s=600, cache_dir_for=lambda team: None):
        self.roots = dict(roots)
        self.interval_s = interval_s
        self.cache_dir_for = cache_dir_for
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._force = False
        self._thread = None
        self._result = {"at": None, "teams": {}}

    def start(self):
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="deck-disk", daemon=True)
            self._thread.start()

    def scan_now(self):
        """Ask for a pass of every team now, starting the thread if it is not running."""
        self._force = True
        self._wake.set()
        self.start()

    def result(self):
        with self._lock:
            return {"at": self._result["at"], "teams": dict(self._result["teams"])}

    def _run(self):
        while True:
            self.scan_pass()
            self._wake.wait(self.interval_s)
            self._wake.clear()

    def scan_pass(self):
        """One measurement of every team (those whose disk.json is still fresh are skipped unless forced)."""
        force, self._force = self._force, False
        for team, root in list(self.roots.items()):
            cache_dir = self.cache_dir_for(team)
            if not force and cache_dir and self._fresh(cache_dir / "disk.json"):
                continue
            entry = self._measure(root)
            if entry is None:
                continue
            entry["at"] = time.time()
            with self._lock:
                self._result["teams"][team] = entry
                self._result["at"] = entry["at"]
            if cache_dir and cache_dir.parent.exists():
                cache_dir.mkdir(exist_ok=True)
                tmp = cache_dir / "disk.json.tmp"
                tmp.write_text(json.dumps(entry))
                tmp.replace(cache_dir / "disk.json")

    def _fresh(self, path):
        data = read_state(path)
        return bool(data) and time.time() - (data.get("at") or 0) < self.interval_s

    @staticmethod
    def _measure(root):
        try:
            # nice: a scan of a large tree must not compete with builds. -d 6 reaches the build folders of
            # worktrees nested a few folders under the root; the 30 min timeout bounds a tree that never finishes.
            done = subprocess.run(["nice", "-n", "19", "du", "-k", "-d", "6", str(root)], capture_output=True,
                                  text=True, timeout=1800)
        except (OSError, subprocess.SubprocessError):
            return None
        return parse_du(done.stdout, root) if done.stdout else None
