from __future__ import annotations

import sys
from pathlib import Path

from dan.manifest import reader
from dan.manifest.launch import expand_value
from dan.runtime.git import flat, short


class _TeamPaths:
    """Team's files and folders per session (ledger, channels, inboxes), pins, units, links and commands. A base of Team."""

    def ledger(self, name):
        return self.session_dir(name) / "ledger"

    def scratchpad(self, name):
        return self.session_dir(name) / "scratchpad"

    def lane_channel(self, lane):
        return self.lane_dir(lane) / "ledger" / "channel.log"

    def assistant_channel(self, name):
        if not self.managed(name) or not self.tier_of(name):
            return self.home / f"{name}.log"
        return self.ledger(name) / "channel.log"

    def inbox(self, name):
        """Where messages for a session land, one file each. An external
        assistant's inbox lives in team/, not in its own home."""
        if name in self.assistants and not self.managed(name):
            return self.home / "inboxes" / name
        return self.ledger(name) / "inbox"

    def seen_file(self, name):
        if name in self.assistants and not self.managed(name):
            return self.home / f"{name}.seen.json"
        return self.ledger(name) / "seen.json"

    def expand(self, value: str) -> str:
        return expand_value(value, self.root, self.home, lambda v: str(self.session.expand(Path(v))))

    def pin_dir(self, name):
        return self.root / name

    def pin_branch(self):
        return f"pin/{self.product}"

    def pin_path(self, name, ref=None):
        x = self.pins[name]
        repo = self.session.expand(Path(x["repo"]))
        return self.pin_dir(name) / f"{self.session.repo_name_of(repo)}-{short(ref or x['ref'])}-pin"

    def unit_branch(self, lane, feature):
        return f"unit/{lane}/{feature}"

    def unit_wt(self, lane, feature):
        return self.lane_dir(lane) / f"{self.repo_name}-{lane}-{feature}"

    def link_channel(self, other):
        """A channel shared with another team's orchestrator, or with another
        team's external assistant listed in `links` by name (e.g. Backporter)."""
        return self.links_dir / ("--".join(sorted([self.product, other])) + ".log")

    def assistant_links(self, name):
        """Teams an assistant of this team talks to directly: its `links`."""
        return self.assistants.get(name, {}).get("links", [])

    def assistant_link_channel(self, name, team):
        return self.links_dir / ("--".join(sorted([name, team])) + ".log")

    def cmd(self, verb):
        return f"{self.session.TOOL} {verb} {self.manifest}"

    def profile_of(self, name):
        return self.profiles["leadership" if name in self.staff() else "workcrew"]

    def restart_file(self):
        return self.root / "restart-orchestrator.command"


class _TeamSessions:
    """Team's manifest reads per session: mode, designers, lane classes, compaction, effort, names. A base of Team."""

    @property
    def lab(self):
        return self.mode == "lab"

    @property
    def target(self):
        """The branch lanes push up to and pull down from."""
        return self.base if self.lab else self.exchange

    def designers(self):
        return [n for n, a in self.assistants.items() if a.get("role") == "designer"]

    def spec_authors(self):
        return ["Bob", *self.designers(), self.orc_name()]

    def lane_class_of(self, lane):
        """(model, effort, coder) for a lane: its lane_class when listed, else the team's."""
        for c in self.lane_classes.values():
            if lane in c.get("lanes", []):
                return (c.get("model", self.lane_model), c.get("effort", self.effort), c.get("coder", self.lane_coder))
        return (self.lane_model, self.lane_effort, self.lane_coder)

    def compact_window_of(self, name):
        """The auto-compact window a manifest sets for a session (orc_compact_window,
        an assistant's compact_window, else compact_window), or None: then codeteam
        sets none and Claude Code's own default applies (Bob, 2026-10-25: the 200k
        default made the models dumber; the 1M-window models compact at about 967k)."""
        default = self.m.get("compact_window")
        if name == "orc":
            v = self.m.get("orc_compact_window", default)
        elif name in self.assistants:
            v = self.assistants[name].get("compact_window", default)
        else:
            v = default
        return int(v) if v else None

    def effort_of(self, name):
        if name == "orc":
            return self.effort
        if name in self.assistants:
            return self.assistants[name].get("effort", self.effort)
        return self.lane_class_of(name)[1]

    def managed(self, name):
        return not self.assistants.get(name, {}).get("external", False)

    def staff(self):
        """The orchestrator and the managed assistants."""
        return ["orc", *[a for a in self.assistants if self.managed(a)]]

    def orc_name(self):
        """The orchestrator's session name: the manifest's orc_name when set, else Orc-<Title>."""
        v = self.m.get("orc_name")
        return v if v else f"Orc-{self.title}"

    def display(self, name):
        return self.orc_name() if name == "orc" else name

    @property
    def repo_name(self):
        if not self._repo_name:
            self._repo_name = self.session.repo_name_of(self.repo)
        return self._repo_name


class _TeamTiers:
    """Team's tiers and where each session works. A base of Team."""

    # ---- tiers: one checkout each, shared by the sessions working in it
    def tiers(self):
        return ["design"] if self.lab else ["design", "integration", "exchange"]

    def tier_dir(self, tier):
        return self.root / tier

    def tier_wt(self, tier):
        if tier == "design":
            return self.repo
        if tier == "integration":
            return self.tier_dir(tier) / f"{self.repo_name}-{short(self.base)}-integration"
        if tier == "exchange":
            return self.tier_dir(tier) / f"{self.repo_name}-{short(self.integration)}-exchange"
        sys.exit(f"unknown tier {tier}")

    def tier_branch(self, tier):
        return {"design": self.base, "integration": self.integration, "exchange": self.exchange}[tier]

    def design_wt_expected(self):
        return self.tier_dir("design") / f"{self.repo_name}-{flat(self.base)}"

    def int_wt(self):
        return self.tier_wt("integration")

    def ex_wt(self):
        return self.tier_wt("exchange")

    def tier_of(self, name):
        if name == "orc":
            return "design"
        a = self.assistants.get(name)
        if a and self.managed(name):
            return a.get("tier")  # None for an assistant with its own home
        return None

    def lane_dir(self, lane):
        return self.root / "workcrews" / lane

    def assistant_home(self, name):
        a = self.assistants[name]
        return self.session.expand(Path(a.get("home", a.get("worktree", ""))))

    def assistant_cwd(self, name) -> Path:
        if not self.managed(name) or not self.tier_of(name):
            return self.assistant_home(name)
        if (self.m.get("land") or {}).get("enabled") and self.tier_of(name) in ("exchange", "integration"):
            return self.session_dir(name)  # v5: those checkouts are retired; Kong reads diffs by command
        return self.tier_wt(self.tier_of(name))

    def session_dir(self, name):
        """The folder holding a session's ledger/ and scratchpad/."""
        tier = self.tier_of(name)
        if tier:
            return self.tier_dir(tier) / self.display(name)
        if name in self.assistants and self.managed(name):
            return self.tier_dir("design") / self.display(name)  # own home: records beside the leaders'
        if name in self.assistants:
            return self.assistant_home(name)
        return self.lane_dir(name)


class Team(_TeamSessions, _TeamTiers, _TeamPaths):
    def __init__(self, manifest):
        self.manifest = self.session.ports.files.resolve(self.session.expand(Path(manifest)))
        m = reader.loads(self.session.ports.files.read_text(self.manifest))
        self.m = m
        for key in ("product", "repo", "base"):
            if key not in m:
                sys.exit(f"manifest {self.manifest} is missing '{key}'")
        self.product = m["product"]
        self.title = self.product[:1].upper() + self.product[1:]
        # The base checkout: a clone or worktree on `base`, in design/.
        self.repo = self.session.expand(Path(m["repo"]))
        self.base = m["base"]
        self.mode = m.get("mode", "factory")
        if self.mode not in ("factory", "lab", "studio"):
            sys.exit(f"mode must be 'factory', 'lab' or 'studio', not '{self.mode}'")
        if self.mode == "studio":
            sys.exit(
                "studio teams (one external expert) are not built yet; "
                "run the agent as an external assistant of the team it serves"
            )
        self.exchange = m.get("exchange", "exchange")
        self.integration = m.get("integration", "integration")
        self.root = self.session.expand(Path(reader.session_root(m)))
        src = m.get("claude_source", "")
        self.claude_source = self.session.expand(Path(src)) if src else None
        self.orc_agent = m.get("orc_agent", "")
        self.lane_agent = m.get("lane_agent", "")
        # The model is always passed explicitly. --model wins over an agent
        # file's pinned model (verified 2026-10-13), and nothing is left to
        # user settings, which isolation removes.
        self.model = m.get("model", "")
        self.orc_model = m.get("orc_model", self.model)
        self.lane_model = m.get("lane_model", self.model)
        self.effort = m.get("effort", "")
        self.lane_coder = m.get("lane_coder", "bilby-mid")
        # Effort for zone coordinators; defaults to the team's effort.
        self.lane_effort = m.get("lane_effort", self.effort)
        # Command run in the source worktree before squash, push-up or promote moves a
        # branch; {target} is the branch. Empty: no gate.
        self.gate = m.get("gate", "")
        # [lane_class.<name>] tables: model, effort and coder for a named set of lanes.
        self.lane_classes = m.get("lane_class", {})
        default_mode = m.get("permission_mode", "")
        # Lanes stay inside their worktree. The orchestrator routes across
        # worktrees. Each assistant sets its own mode in the manifest.
        self.lane_permission_mode = m.get("lane_permission_mode", default_mode)
        self.orc_permission_mode = m.get("orc_permission_mode", default_mode)
        self.prefix = m.get("lane_branch_prefix", "lane/")
        self.lane_specs = m.get("lanes", [])
        self.pilot = m.get("pilot", [])
        # Assistants are standing sessions. Each works in one tier's checkout:
        # design (the base checkout), integration or exchange; several may
        # share a checkout, and each has its own records folder in that tier.
        self.assistants = {a["name"]: a for a in m.get("assistants", [])}
        tiers = ("design",) if self.lab else ("design", "integration", "exchange")
        for n, a in self.assistants.items():
            if a.get("external"):
                if not a.get("home", a.get("worktree")):
                    sys.exit(f"external assistant {n} needs `home`")
            elif a.get("tier") not in tiers and not a.get("home"):
                sys.exit(f"assistant {n}: tier must be one of {', '.join(tiers)}, or set `home`")
            elif a.get("tier") and a.get("home"):
                sys.exit(f"assistant {n}: set `tier` or `home`, not both")
        # external = true: the assistant keeps its own long-lived session in its
        # own home. codeteam gives it a channel and a role file, and never
        # launches, sleeps or stops it.
        # home without external (2026-10-27, Backporter): a standing session codeteam runs like any
        # other, working in its own home instead of a tier's checkout; its records live in the
        # design tier beside the orchestrator's.
        self.builder = m.get("builder", "")  # assistant that runs integrate/promote
        self.guard = m.get("guard", "")  # assistant that reviews each push-up
        # guard_per = "feature": the guard reviews a feature once, when the
        # orchestrator names it ready, instead of every push-up.
        self.guard_per = m.get("guard_per", "push")
        # isolate: sessions load only project settings and no MCP servers,
        # so they cannot reach the user's real Moot estate or user plugins.
        self.isolate = m.get("isolate", False)
        # local_only: branches cannot be pushed implicitly, and every role
        # prompt says the team works locally. No backups are pushed.
        self.local_only = m.get("local_only", False)
        # backup: codeteam pushes every branch it moves (never the base) to origin.
        self.backup = m.get("backup", True) and not self.local_only
        # Environment exported in every launch script. Values may use ~
        # and {home} (this team's runtime home).
        self.env = m.get("env", {})
        # Other teams whose orchestrators share a channel with this one.
        self.links = m.get("links", [])
        # start_lanes_in_batches = N: launch starts the orchestrator and staff;
        # the orchestrator's first task starts the lanes N at a time.
        self.batch = int(m.get("start_lanes_in_batches", 0))
        # Run in a lane's worktree before its session goes dark.
        self.sleep_clean = m.get("sleep_clean", "")
        # Read-only checkouts of other repos, e.g. Moot for a benchmark lab.
        # Each lives in <root>/<name>/<repo>-<ref>-pin on branch pin/<product>,
        # with a stable `current` link.
        self.pins = {x["name"]: x for x in m.get("pins", [])}
        # Links made inside every session folder, e.g. benchmark-work -> {root}/benchmark-work,
        # for tools that look for data beside the checkout they run from.
        self.session_links = m.get("session_links", {})
        # Terminal profiles for launch windows: the orchestrator and assistants
        # (leadership) and the lanes (workcrew).
        self.profiles = {"leadership": m.get("leadership_profile", ""), "workcrew": m.get("workcrew_profile", "")}
        # Links made beside the base checkout, in design/.
        self.root_links = m.get("root_links", {})
        # Everything lives under the team folder in ~/devlop.
        self.home = self.root / "team"
        self.links_dir = self.root.parent / "team-links"
        self.team_file = self.home / "team.json"
        self.sessions_file = self.home / "sessions.json"
        self.general = self.home / "general.log"
        self._repo_name = m.get("repo_name", "")
