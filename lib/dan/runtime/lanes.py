from __future__ import annotations

import contextlib
import fnmatch
import sys
from pathlib import Path

from dan.manifest.landing import land_v55, landing
from dan.runtime.git import branch_exists, git, ref_exists, short

from .covering_lane import drop_covered
from .lane_declared import glob_parts, lane_declared
from .resources import Resources
from dan.ports.files import is_file
from .team import Team


class Lanes(Resources):
    def _zone_folder_lane(self, t, rec) -> bool:
        return landing(t) and not rec.get("ref")

    def discover_lanes(self, t: Team, base_ref: str) -> dict:
        lanes = {}

        def add(name, rec):
            if name in lanes and lanes[name]["path"] != rec["path"]:
                sys.exit(f"lane name clash '{name}': {lanes[name]['path']} and {rec['path']}")
            lanes[name] = rec

        def record(spec, name, path):
            guide = spec.get("guide") or (f"docs/lanes/{name}.md" if path == "." else f"{path}/AGENTS.md")
            return {
                "path": path,
                "role": spec.get("role", "owner"),
                "job": spec.get("job", ""),
                "guide": guide,
                "repo": spec.get("repo", ""),
                "ref": spec.get("ref", ""),
                "workdir": spec.get("workdir", ""),
                "owns": spec.get("owns", []),
                "test": spec.get("test", ""),
            }

        for spec in t.lane_specs:
            if spec.get("repo"):
                repo = self.expand(Path(spec["repo"]))
                name = spec.get("name") or sys.exit(f"pinned lane needs a name: {spec}")
                ref = spec.get("ref") or sys.exit(f"pinned lane '{name}' needs a ref")
                if not ref_exists(self.ports, repo, ref):
                    self.warn(f"lane '{name}': ref {ref} not found in {repo}; skipped")
                    continue
                add(name, record(spec, name, spec.get("path", ".")))
            elif "glob" in spec:
                g = spec["glob"]
                parent, pattern = glob_parts(g)
                ref = f"{base_ref}:{parent}" if parent else base_ref
                r = git(self.ports, t.repo, "ls-tree", "-d", "--name-only", ref, check=False)
                if r.returncode:
                    self.warn(f"lane glob '{g.strip('/')}': '{parent}' is not in {base_ref}; skipped")
                    continue
                for name in r.stdout.split():
                    if fnmatch.fnmatch(name, pattern):
                        add(name, record(spec, name, f"{parent}/{name}" if parent else name))
            elif "path" in spec:
                p = spec["path"].strip("/") or "."
                name = spec.get("name") or Path(p).name
                if p != "." and git(self.ports, t.repo, "cat-file", "-e", f"{base_ref}:{p}", check=False).returncode:
                    self.warn(f"lane path '{p}' is not in {base_ref}; skipped")
                    continue
                for x in spec.get("owns", []):
                    if git(self.ports, t.repo, "cat-file", "-e", f"{base_ref}:{x}", check=False).returncode:
                        self.warn(f"lane '{name}': owned path '{x}' is not in {base_ref}")
                add(name, record(spec, name, p))
        return dict(sorted(lanes.items()))

    @staticmethod
    def lane_branch(t, name, rec) -> str:
        """lane/<lane>; a lane pinned to another repo's ref works on pin/<product>/<lane>."""
        return f"pin/{t.product}/{name}" if rec.get("ref") else t.prefix + name

    def lane_cwd(self, t, name, rec) -> Path:
        """The folder a lane's coordinator starts in. On a v5.5 team a zone-folder lane starts in its zone folder
        (zwt/<lane>) so CodeGraph serves the zone, once that folder is ready (zone_fallback says when it is not).
        Launch never creates it: land makes it at work order cut. Render's relink_claude provisions an existing one,
        and cmd_launch renders before it launches, so it is ready from that launch (never when it holds the repo's own
        .claude, which relink_claude leaves alone). Until then the session starts in the lane folder, and cmd_launch
        says so on stderr when it launches. A v5.4 landing team has no zone folders: its zone-folder lanes start in the
        lane folder. Other lanes start in their workdir or their worktree. Prints nothing."""
        if self._zone_folder_lane(t, rec):
            if not land_v55(t) or self.zone_fallback(t, name, rec):
                return t.lane_dir(name)
            return t.root / "zwt" / name
        if rec.get("workdir"):
            return self.expand(Path(rec["workdir"]))
        wt = self.lane_wt(t, name, rec)
        return wt if rec["path"] == "." else wt / rec["path"]

    def lane_ledger_dir(self, t, name, rec) -> Path:
        """Use the lane folder (workcrews/<lane>) for a v5 lane without a ref, which has no standing worktree;
        otherwise use the lane worktree. On a v5.5 team the coordinator's session starts in its zone folder once that
        folder is ready, but its ledger stays here."""
        return t.lane_dir(name) if self._zone_folder_lane(t, rec) else self.lane_wt(t, name, rec)

    def lane_repo(self, t, rec) -> Path:
        return self.expand(Path(rec["repo"])) if rec.get("repo") else t.repo

    def lane_wt(self, t, name, rec) -> Path:
        """<repo>-<parent>-<lane>, inside workcrews/<lane>/."""
        if rec.get("ref"):
            return t.lane_dir(name) / f"{self.repo_name_of(self.lane_repo(t, rec))}-{short(rec['ref'])}-{name}"
        return t.lane_dir(name) / f"{t.repo_name}-{short(t.target)}-{name}"

    def zone_folders(self, t, lanes: dict) -> list[Path]:
        """Standing worktrees in lane order, then v5.5 zone directories in name order."""
        folders = [self.lane_wt(t, name, rec) for name, rec in lanes.items()]
        root = t.root / "zwt"
        files = self.ports.files
        if land_v55(t) and files.is_dir(root):
            folders.extend(root / name for name in sorted(files.list_folder(root)) if files.is_dir(root / name))
        return folders

    def resolve_base(self, t: Team) -> str:
        if branch_exists(self.ports, t.repo, t.base):
            return t.base
        if ref_exists(self.ports, t.repo, f"origin/{t.base}"):
            # LIFTED fallback idea (create_worktree): use the other side when one is missing.
            return f"origin/{t.base}"
        sys.exit(f"base branch '{t.base}' not found locally or on origin in {t.repo}")

    def tool_version(self, name: str) -> str:
        """'<first line of `name --version`> (<path>)' for the tool, found by share's find_tool (PATH, then the local bin
        dir); 'missing (not on PATH nor in <find_tool's second place>)' when neither has it (with no home known that
        place reads '~/.local/bin (not searched: no home known)'), 'unknown (<path>)' when it will not report a version.
        Never raises: push-up calls it after the branch has already moved on exchange."""

        path, places = self.ports.find_tool(name)
        if path is None:
            return f"missing (not on {places[0]} nor in {places[1]})"
        try:
            r = self.ports.run([path, "--version"], capture_output=True, text=True, errors="replace")
        except OSError:
            return f"unknown ({path})"
        lines = (r.stdout.strip() or r.stderr.strip()).splitlines()
        if r.returncode != 0 or not lines:
            return f"unknown ({path})"
        return f"{lines[0].strip()} ({path})"

    def zone_fallback(self, t, name, rec) -> tuple[Path, Path] | None:
        if not (self._zone_folder_lane(t, rec) and land_v55(t)):
            return None
        zone = t.root / "zwt" / name
        if is_file(self.ports.files, zone / ".git") and self.ours(zone / ".claude"):
            return None
        return zone, t.lane_dir(name)

    def _lanes_to_add(self, t: Team, team: dict, found: dict) -> list[str]:
        lanes = team["lanes"]
        names = sorted(found.keys() - lanes.keys())
        covered = drop_covered(names, {**lanes, **found}, t.lane_specs)
        for n, owner in covered.items():
            self.say_line(f"lanes: {n} is covered by lane {owner}; not added")
        remaining = [n for n in names if n not in covered]
        if remaining and "lane_subset" in team:
            self.say_line("lanes: lane_subset skips " + ", ".join(remaining))
            return []
        added = []
        for n in remaining:
            folder = t.lane_dir(n)
            if self.ports.files.exists(folder):
                added.append(n)
            else:
                self.say_line(f"lanes: {n} has no folder {folder}; not added")
        return added

    def sync_lanes(self, t: Team, team: dict) -> None:
        try:
            found = self.discover_lanes(t, t.base)
        except SystemExit:
            return
        keys = ("path", "owns", "job", "test", "role", "guide")
        lanes = team.setdefault("lanes", {})
        removed = {n for n, r in lanes.items() if n not in found and not lane_declared(t.lane_specs, n, r)}
        added = self._lanes_to_add(t, team, found)
        changed = [
            n for n, r in lanes.items() if n in found
            and any((r.get(k) or None) != (found[n].get(k) or None) for k in keys)
        ]
        if not any((changed, added, removed)):
            return

        with self.locked(t.team_file.with_suffix(".lock")) if self._TEAM_LOCK is None else contextlib.nullcontext():
            disk = self.load_json(t.team_file, None) or team
            for records in (disk.setdefault("lanes", {}), lanes):
                for n in changed:
                    records[n].update({k: found[n].get(k) for k in keys})
                    records[n].pop("jin_checks", None)
                records.update({n: found[n] for n in added})
                for n in removed:
                    records.pop(n, None)
            self.save_json(t.team_file, disk)
        for action, names in (("follows the manifest for", changed), ("adds", added), ("drops", sorted(removed))):
            if names:
                self.say_line(f"lanes: team.json {action} " + ", ".join(names))
