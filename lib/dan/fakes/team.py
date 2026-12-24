"""Seats derived from a manifest and a live in-memory team.json."""
import json
import re
from functools import partial
from pathlib import Path

from dan.manifest import launch, reader
from dan.manifest.landing import uses_v55
from dan.model.team import (
    LanePaths,
    LaunchConfig,
    LaunchTarget,
    SeatData,
    TeamJson,
    Zone,
)


class FakeSeats:
    def __init__(self, manifest, path, files, tool):
        self.path, self.files, self.tool = path, files, tool
        self.path_head = [str(tool / "bin")]
        self.environment = launch.auto_mode_environment(self._path("~"), tool)
        self.role_templates = {}
        root = self._path(reader.session_root(manifest))
        home = root / "team"
        assistants = {a["name"]: a for a in manifest.get("assistants", [])}
        staff = ("orc", *(key for key, a in assistants.items() if not a.get("external")))
        channels = {key: root / a["tier"] / key / "ledger/channel.log"
                    if a.get("tier") and key in staff else home / f"{key}.log" for key, a in assistants.items()}
        self.data = SeatData(manifest, root, home, root / "workcrews", staff, assistants, home / "general.log", channels)
        files.ensure_folder(home)
        lanes = {row["name"]: {k: v for k, v in row.items() if k != "name"} for row in manifest.get("lanes", [])}
        files.write_text(home / "team.json", json.dumps({"lanes": lanes}))

    def _path(self, value):
        return Path(self.files.expanduser(str(value), strict=True))

    def inbox(self, key: str) -> Path:
        if self.data.assistants.get(key, {}).get("external"):
            return self.data.home / "inboxes" / key
        return self.launch_target(self.team_json(), key).session_dir / "ledger/inbox"

    def team_json(self) -> TeamJson:
        path = self.data.home / "team.json"
        team = json.loads(self.files.read_text(path)) if self.files.exists(path) else None
        if not team:
            raise SystemExit(f"no team at {self.data.home}; run codeteam init first")
        return team

    def render_roles(self, team: TeamJson) -> None:
        folder = self.data.home / "roles"
        self.files.ensure_folder(folder)
        for key in (*self.data.staff, *team["lanes"]):
            target = self.launch_target(team, key)
            self.files.write_text(target.role, self.role_templates.get(key, f"# {target.display}\n"))

    def _tier(self, tier):
        m = self.data.manifest
        if tier == "design":
            return self._path(m["repo"])
        base = m["base"] if tier == "integration" else m.get("integration", "integration")
        repo = m.get("repo_name") or self._path(m["repo"]).name.removesuffix(".git")
        return self.data.root / tier / f"{repo}-{base.split('/')[0]}-{tier}"

    def lane_paths(self, key: str, lane: Zone) -> LanePaths:
        m = self.data.manifest
        lab = m.get("mode") == "lab"
        folder = self.data.workcrews / key
        ref = lane.get("ref")
        branch = ref or (m["base"] if lab else m.get("exchange", "exchange"))
        repo = self._path(lane.get("repo", m["repo"])).name.removesuffix(".git")
        name = repo if ref else m.get("repo_name") or repo
        wt = folder / f"{name}-{branch.split('/')[0]}-{key}"
        ledger = folder if m.get("land", {}).get("enabled") and not ref else wt
        return LanePaths(wt, ledger, None if lab else self._tier("exchange"))

    def _lane_cwd(self, key, lane):
        paths = self.lane_paths(key, lane)
        if paths.ledger != paths.worktree:
            zone = self.data.root / "zwt" / key
            marker = zone / ".claude/.gitignore"
            if (uses_v55(self.data.manifest) and self.files.exists(zone / ".git")
                    and self.files.info(zone / ".git").is_file and self.files.exists(marker)
                    and self.files.read_text(marker).strip() == "*"):
                return zone
            return paths.ledger
        if lane.get("workdir"):
            return self._path(lane["workdir"])
        return paths.worktree / lane["path"]

    def _lane_class(self, key):
        m = self.data.manifest
        return next((c for c in m.get("lane_class", {}).values() if key in c.get("lanes", ())), None)

    def launch_target(self, team: TeamJson, key: str, resume_sid: str | None = None) -> LaunchTarget:
        m, root = self.data.manifest, self.data.root
        model = m.get("model", "")
        mode = m.get("lane_permission_mode", m.get("permission_mode", ""))
        if key == "orc":
            product = m["product"]
            display = m.get("orc_name") or f"Orc-{product[:1].upper()}{product[1:]}"
            cwd, folder = self._tier("design"), root / "design" / display
            agent, model = m.get("orc_agent", ""), m.get("orc_model", model)
            mode = m.get("orc_permission_mode", m.get("permission_mode", ""))
        elif key in self.data.assistants:
            a = self.data.assistants[key]
            tier = a.get("tier") if not a.get("external") else None
            display, agent, mode = key, a.get("agent", ""), a.get("permission_mode", mode)
            folder = root / (tier or "design") / key
            if tier:
                cwd = folder if tier != "design" and m.get("land", {}).get("enabled") else self._tier(tier)
            else:
                cwd = self._path(a.get("home") or a["worktree"])
                if a.get("external"):
                    folder = cwd
            if agent == "docs":
                model = m.get("land", {}).get("docs_model") or "claude-haiku-5-5"
            model = a.get("model", model)
        else:
            cwd, folder = self._lane_cwd(key, team["lanes"][key]), self.data.workcrews / key
            spec = self._lane_class(key) or {}
            display, agent = f"Coord-{key}", spec.get("coder", m.get("lane_coder", "bilby-mid"))
            model = spec.get("model", m.get("lane_model", model))
        slug = re.sub("[^A-Za-z0-9]", "-", str(cwd))
        transcript = self._path("~/.claude/projects") / slug / f"{resume_sid}.jsonl" if resume_sid else None
        return LaunchTarget(cwd, display, agent, self.data.home / f"roles/{key}.md", mode, model, folder,
                            "claude", transcript)

    def launch_config(self, key: str, target: LaunchTarget) -> LaunchConfig:
        m = self.data.manifest
        effort, compact = m.get("effort", ""), m.get("compact_window")
        if key == "orc":
            compact = m.get("orc_compact_window", compact)
        elif key in self.data.assistants:
            a = self.data.assistants[key]
            effort, compact = a.get("effort", effort), a.get("compact_window", compact)
        else:
            spec = self._lane_class(key)
            effort = spec.get("effort", effort) if spec else m.get("lane_effort", effort)
        compact = int(compact) if compact else None
        flags = launch.flag_words(target.agent, target.model, effort, target.mode, m.get("isolate"))
        settings = launch.launch_settings(target.session_dir / "ledger", self.data.home, self.tool, compact,
                                          m.get("session_cache_ttl", "1h"), self.environment, False)
        v55 = uses_v55(m)
        values = launch.session_variables(launch.SESSION_ENV_DEFAULTS, m.get("env", {}), v55)
        expand = partial(self.files.expanduser, strict=True)
        env = {k: launch.expand_value(v, self.data.root, self.data.home, expand) for k, v in values.items()}
        rows = launch.export_rows(env, target.session_dir / "scratchpad", key, target.display, self.tool, self.path,
                                  target.model, effort, m.get("gpt_context_tokens"), compact, self.path_head, v55,
                                  raw_env=m.get("env", {}))
        lanes = self.team_json()["lanes"]
        if key in lanes:
            paths = self.lane_paths(key, lanes[key])
            rows += launch.lane_exports(lanes[key], self._tier("exchange"), paths.worktree, self.tool)
        return LaunchConfig(flags, settings, rows, self.path_head.copy(), self.tool / "mcp.json")


class RequestTeam:
    """Work orders, notifications and the landing log in an isolated team."""
    v55 = True

    def __init__(self, ports, root=Path("/team")):
        self.zones = {}
        self.m = {}
        self.root = root
        self.dir = root / "land"
        self.manifest = root / "team.toml"
        self.integration = "integration"
        self.notifications = []
        self.die = ports.die
        self.repo = root / "repo"
        self.base = "main"
        self.line = "main"
        self.store = self.repo
        self.files = ports.files
        self.files.ensure_folder(self.dir / "wo")
        self.files.ensure_folder(self.repo)
        ports.save_record = self.save_record

    @property
    def cfg(self):
        return self.m.get("land", {})

    def c(self, key, default):
        return self.cfg.get(key, default)

    def wo_file(self, wo):
        return self.dir / "wo" / f"{wo}.json"

    def land_file(self, name):
        return self.dir / name

    def wo(self, wo):
        path = self.wo_file(wo)
        if not self.files.exists(path):
            self.die(f"unknown work order {wo}")
        return json.loads(self.files.read_text(path))

    def save_record(self, path, record):
        self.files.write_atomic(path, json.dumps(record, indent=1) + "\n", durable=True)

    def save_wo(self, rec):
        self.save_record(self.wo_file(rec["wo"]), rec)

    def notify(self, to, kind, text):
        self.notifications.append((to, kind, text))

    def log(self, row):
        self.files.append(self.dir / "landed.log", json.dumps(row) + "\n")
