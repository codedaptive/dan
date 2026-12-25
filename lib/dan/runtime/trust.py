from __future__ import annotations

import json
from pathlib import Path

from .director_includes import director_includes
from .resources import Resources
from .team import Team


class Trust(Resources):
    def cmd_trust(self, t: Team, args):
        team = self.load_team(t)
        approved, withheld = self.director_trust(t)
        ok, _ = self.trust_folders(self.launch_dirs(t, team), includes=approved, withheld=withheld)
        print(f"{t.product}: {ok} launch folders trusted", file=self.ports.stdout())

    def director_trust(self, t: Team) -> tuple[list[str], list[str]]:
        approved, withheld, lines = director_includes(self.ports.files, t)
        for line in lines:
            self.say_line(line)
        return approved, withheld

    def trust_director_homes(self, t: Team) -> None:
        if not t.m.get("trust", True):
            return
        approved, withheld = self.director_trust(t)
        if approved or withheld:
            self.trust_folders(approved + withheld, includes=approved, withheld=withheld)

    def launch_dirs(self, t, team):
        dirs = [t.repo if n == "orc" else t.assistant_cwd(n) for n in t.staff()]
        dirs += [self.lane_cwd(t, n, r) for n, r in team["lanes"].items()]
        return sorted({str(d) for d in dirs})

    def trust_folders(
        self, paths: list[str], includes: list[str] | tuple[str, ...] = (), withheld: list[str] | tuple[str, ...] = ()
    ) -> tuple[int, int]:
        """Mark folders as trusted in ~/.claude.json, so a session started there
        opens without the "trust this folder" prompt. Running sessions also write
        that file, so this merges into a fresh read, writes atomically, and checks
        the flags stuck; it retries a few times if a session wrote over them.
        A missing file is created with the entries and one line naming it; a file
        that is not a JSON object is left untouched with one warning, and the call
        returns (0 trusted) so init carries on."""
        approval = "hasClaudeMdExternalIncludesApproved"

        def missing_paths(projects):
            return [x for x in paths
                    if not projects.get(x, {}).get("hasTrustDialogAccepted")
                    or (x in includes and not projects[x].get(approval))
                    or (x in withheld and approval in projects[x])]

        cfg_path = Path(self.ports.env.get("CODETEAM_CLAUDE_JSON", self.home() / ".claude.json"))
        created = not self.ports.files.exists(cfg_path)
        for attempt in range(5):
            cfg = self._read_config(cfg_path)
            if cfg is None:
                return 0, attempt
            projects = cfg.setdefault("projects", {})
            missing = missing_paths(projects)
            if not missing:
                return len(paths), attempt
            for x in missing:
                entry = projects.setdefault(x, {})
                entry["hasTrustDialogAccepted"] = True
                if x in includes:
                    entry[approval] = True
                elif x in withheld:
                    entry.pop(approval, None)
                entry.setdefault("hasCompletedProjectOnboarding", True)
            tmp = cfg_path.with_name(cfg_path.name + ".codeteam-tmp")
            self.ports.files.write_text(tmp, json.dumps(cfg, indent=2))
            self.ports.files.move_atomic(tmp, cfg_path)
            if created:
                self.say_line(f"created {cfg_path} with {len(missing)} trusted folders")
                created = False
            self.ports.clock.sleep(1.5)
        cfg = self._read_config(cfg_path) or {}
        still = missing_paths(cfg.get("projects", {}))
        if still:
            self.warn(f"{len(still)} folders still untrusted after retries")
        return len(paths) - len(still), 5

    def _read_config(self, cfg_path):
        """The file's object, {} when it is missing, or None (after one warning) when it is not a JSON object:
        rewriting a file in a shape this code does not know could lose the user's settings."""
        if not self.ports.files.exists(cfg_path):
            return {}
        try:
            cfg = json.loads(self.ports.files.read_text(cfg_path))
        except ValueError:
            cfg = None
        if isinstance(cfg, dict):
            return cfg
        self.warn(f"{cfg_path} is not a JSON object; left it untouched, so no folders were trusted")
        return None
