from __future__ import annotations

import json
from pathlib import Path

from dan.paths.env_name import env_name

from .director_includes import director_includes
from .resources import Resources
from .team import Team
from .withheld_folders import withheld_folders


class Trust(Resources):
    def cmd_trust(self, t: Team, args):
        team = self.load_team(t)
        folders, approved, lines = director_includes(self.ports.files, t)
        for line in lines:
            self.say_line(line)
        ok, _ = self.trust_folders(
            self.launch_dirs(t, team), includes=approved, withheld=withheld_folders(folders, approved)
        )
        print(f"{t.product}: {ok} launch folders trusted", file=self.ports.stdout())

    def launch_dirs(self, t, team):
        dirs = [t.repo if n == "orc" else t.assistant_cwd(n) for n in t.staff()]
        dirs += [self.lane_cwd(t, n, r) for n, r in team["lanes"].items()]
        return sorted({str(d) for d in dirs})

    def trust_folders(
        self, paths: list[str], includes: list[str] | tuple[str, ...] = (), withheld: list[str] | tuple[str, ...] = ()
    ) -> tuple[int, int]:
        approval = "hasClaudeMdExternalIncludesApproved"

        def missing_paths(projects):
            return [path for path in paths
                    if not projects.get(path, {}).get("hasTrustDialogAccepted")
                    or (path in includes and not projects[path].get(approval))
                    or (path in withheld and approval in projects[path])]

        cfg_path = Path(self.ports.env.get(env_name("CODETEAM_CLAUDE_JSON"), self.home() / ".claude.json"))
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
