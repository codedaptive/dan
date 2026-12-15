from __future__ import annotations

import json
import sys
from pathlib import Path

from .resources import Resources


class Records(Resources):
    def load_json(self, p: Path, default):
        return json.loads(self.ports.files.read_text(p)) if self.ports.files.exists(p) else default

    def load_team(self, t, write=False):
        """Read team.json. With write=True, first take the team lock and hold it until
        this command exits, so two commands never overwrite each other's changes."""
        if write and self._TEAM_LOCK is None and self.ports.files.exists(t.team_file.parent):
            self._TEAM_LOCK = self.ports.files.lock(t.team_file.with_suffix(".lock"), mode=0o666)

        team = self.load_json(t.team_file, None)
        if not team:
            sys.exit(f"no team at {t.home}; run codeteam init first")
        return team

    def release_team_lock(self):
        """Release the team lock load_team(write=True) took, after the caller has saved."""
        if self._TEAM_LOCK is not None:
            self.ports.files.unlock(self._TEAM_LOCK)
            self._TEAM_LOCK = None

    def save_json(self, p: Path, data):
        self.ports.files.ensure_folder(p.parent)
        tmp = p.with_suffix(".tmp")
        self.ports.files.write_text(tmp, json.dumps(data, indent=2, sort_keys=True) + "\n")
        self.ports.files.move_atomic(tmp, p)
