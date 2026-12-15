from __future__ import annotations

import contextlib
import fnmatch
import sys
from pathlib import Path

from dan.manifest.landing import land_v55, landing
from dan.runtime.git import branch_exists, git, ref_exists, short

from .resources import Resources
from dan.ports.files import is_file
from .team import Team


class Lanes(Resources):
    def _zone_folder_lane(self, t, rec) -> bool:
        return landing(t) and not rec.get("ref")

    def discover_lanes(self, t: Team, base_ref: str) -> dict:
        """Lane name -> lane record.

        Lane kinds in the manifest:
          glob = "packages/kits/*"           one directory lane per match
          path = "benchmark-ee"              one directory lane
          name = "training", path = "."      a function lane: whole repo, walls = its job
          name = "tooling", path = ".", owns = ["tools", "Makefile"]   whole repo, walls = these paths
          name = "harness", repo = "...", ref = "..."   pinned to another repo's ref
        Optional on any: role (default "owner"), job, guide (default <path>/AGENTS.md),
        workdir (a folder outside the repo where the session starts, such as a data
        folder; code changes still go through the lane's worktree), jin_checks (a ccjin
        team's check ids by level, e.g. { unit = ["typecheck"] }; the record carries it
        only when the entry has it).
        """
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
                **({"jin_checks": spec["jin_checks"]} if "jin_checks" in spec else {}),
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
                g = spec["glob"].strip("/")
                parent, pattern = g.rsplit("/", 1) if "/" in g else ("", g)
                ref = f"{base_ref}:{parent}" if parent else base_ref
                r = git(self.ports, t.repo, "ls-tree", "-d", "--name-only", ref, check=False)
                if r.returncode:
                    self.warn(f"lane glob '{g}': '{parent}' is not in {base_ref}; skipped")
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
        """(zone folder, lane folder) when lane `name` (manifest record `rec`) is a zone-folder lane on a v5.5 team whose
        zone folder (zwt/<lane>) is not ready, so its session starts in the lane folder instead; else None. Ready means a
        ccwuji zone folder: a linked git worktree (a .git file, which CodeGraph's root test needs) that holds codeteam's
        .claude (else the session would run without codeteam's hooks and agents). Prints nothing: a caller that launches
        the session says so itself, as cmd_launch does."""
        if not (self._zone_folder_lane(t, rec) and land_v55(t)):
            return None
        zone = t.root / "zwt" / name
        if is_file(self.ports.files, zone / ".git") and self.ours(zone / ".claude"):
            return None
        return zone, t.lane_dir(name)

    @staticmethod
    def _nameless_jin_checks(t):
        """Exit naming the first manifest [[lanes]] entry that carries jin_checks without a `name`: zonetool's reader
        (lib/dan/zone/lane_jin_checks.py) returns a lane's checks with its entry's name, and finds a lane that owns
        nothing by that name alone."""
        for spec in t.m.get("lanes") or []:
            if "jin_checks" in spec and "name" not in spec:
                where = ", ".join(spec.get("owns") or [spec.get("path") or spec.get("glob") or "."])
                sys.exit(f"lane entry {where}: an entry with jin_checks needs a `name` in the manifest")

    def sync_lanes(self, t, team):
        """team.json's lanes follow the manifest (problem 2, 2026-11-08: tessera's team.json kept src/ and tests/ after its
        manifest moved to crates/, and the guard, which reads team.json, refused every lane). Every render: each lane
        already in team.json gets the manifest's path, owns, job, test, role, guide and jin_checks (dropped when the
        manifest has none, never written as null); lanes are never added or removed here (init chooses them). Written
        under the team lock, and only when something changed. On a ccjin team it first exits, before writing anything,
        on a manifest [[lanes]] entry that carries jin_checks without a `name`."""
        if self.runs_ccjin(t):  # before the try below, which swallows discover_lanes' exits
            self._nameless_jin_checks(t)
        try:
            found = self.discover_lanes(t, t.base)
        except SystemExit:
            return
        keys = ("path", "owns", "job", "test", "role", "guide")
        changed = [
            n
            for n, r in team.get("lanes", {}).items()
            if n in found
            and (
                any((r.get(k) or None) != (found[n].get(k) or None) for k in keys)
                or ("jin_checks" in r, r.get("jin_checks")) != ("jin_checks" in found[n], found[n].get("jin_checks"))
            )
        ]
        if not changed:
            return

        with self.locked(t.team_file.with_suffix(".lock")) if self._TEAM_LOCK is None else contextlib.nullcontext():
            disk = self.load_json(t.team_file, None) or team
            for n in changed:
                for lane in (disk["lanes"][n], team["lanes"][n]):
                    lane.update({k: found[n].get(k) for k in keys})
                    if "jin_checks" in found[n]:
                        lane["jin_checks"] = found[n]["jin_checks"]
                    else:
                        lane.pop("jin_checks", None)
            self.save_json(t.team_file, disk)
        self.say_line("lanes: team.json follows the manifest for " + ", ".join(changed))
