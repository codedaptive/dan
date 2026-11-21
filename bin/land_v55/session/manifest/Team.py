from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


class Team(host._TeamSessions, host._TeamTiers, host._TeamPaths):
    def __init__(self, manifest):
        self.manifest = host.Path(manifest).expanduser().resolve()
        m = host.tomllib.loads(self.manifest.read_text())
        self.m = m
        for key in ("product", "repo", "base"):
            if key not in m:
                host.sys.exit(f"manifest {self.manifest} is missing '{key}'")
        self.product = m["product"]
        self.title = self.product[:1].upper() + self.product[1:]
        # The base checkout: a clone or worktree on `base`, in design/.
        self.repo = host.Path(m["repo"]).expanduser()
        self.base = m["base"]
        self.mode = m.get("mode", "factory")
        if self.mode not in ("factory", "lab", "studio"):
            host.sys.exit(f"mode must be 'factory', 'lab' or 'studio', not '{self.mode}'")
        if self.mode == "studio":
            host.sys.exit("studio teams (one external expert) are not built yet; "
                     "run the agent as an external assistant of the team it serves")
        self.exchange = m.get("exchange", "exchange")
        self.integration = m.get("integration", "integration")
        self.root = host.Path(m.get("worktree_root", f"~/devlop/{self.product}-team")).expanduser()
        src = m.get("claude_source", "")
        self.claude_source = host.Path(src).expanduser() if src else None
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
                    host.sys.exit(f"external assistant {n} needs `home`")
            elif a.get("tier") not in tiers and not a.get("home"):
                host.sys.exit(f"assistant {n}: tier must be one of {', '.join(tiers)}, or set `home`")
            elif a.get("tier") and a.get("home"):
                host.sys.exit(f"assistant {n}: set `tier` or `home`, not both")
        # external = true: the assistant keeps its own long-lived session in its
        # own home. codeteam gives it a channel and a role file, and never
        # launches, sleeps or stops it.
        # home without external (2026-10-27, Backporter): a standing session codeteam runs like any
        # other, working in its own home instead of a tier's checkout; its records live in the
        # design tier beside the orchestrator's.
        self.builder = m.get("builder", "")      # assistant that runs integrate/promote
        self.guard = m.get("guard", "")          # assistant that reviews each push-up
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
        # The rulings register, inside the repo.
        self.rulings = m.get("rulings", "docs/RULINGS.md")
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
        self.profiles = {"leadership": m.get("leadership_profile", ""),
                         "workcrew": m.get("workcrew_profile", "")}
        # Links made beside the base checkout, in design/.
        self.root_links = m.get("root_links", {})
        # Everything lives under the team folder in ~/devlop.
        self.home = self.root / "team"
        self.links_dir = self.root.parent / "team-links"
        self.team_file = self.home / "team.json"
        self.sessions_file = self.home / "sessions.json"
        self.general = self.home / "general.log"
        self._repo_name = m.get("repo_name", "")
