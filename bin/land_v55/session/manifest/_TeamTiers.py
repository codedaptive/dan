from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


class _TeamTiers:
    """Team's tiers and where each session works. A base of Team (Team.py), kept in its own file to keep each small."""

    # ---- tiers: one checkout each, shared by the sessions working in it
    def tiers(self):
        return ["design"] if self.lab else ["design", "integration", "exchange"]

    def tier_dir(self, tier):
        return self.root / tier

    def tier_wt(self, tier):
        if tier == "design":
            return self.repo
        if tier == "integration":
            return self.tier_dir(tier) / f"{self.repo_name}-{host.short(self.base)}-integration"
        if tier == "exchange":
            return self.tier_dir(tier) / f"{self.repo_name}-{host.short(self.integration)}-exchange"
        host.sys.exit(f"unknown tier {tier}")

    def tier_branch(self, tier):
        return {"design": self.base, "integration": self.integration, "exchange": self.exchange}[tier]

    def design_wt_expected(self):
        return self.tier_dir("design") / f"{self.repo_name}-{host.flat(self.base)}"

    def int_wt(self):
        return self.tier_wt("integration")

    def ex_wt(self):
        return self.tier_wt("exchange")

    def tier_of(self, name):
        if name == "orc":
            return "design"
        a = self.assistants.get(name)
        if a and self.managed(name):
            return a.get("tier")       # None for an assistant with its own home
        return None

    def lane_dir(self, lane):
        return self.root / "workcrews" / lane

    def assistant_home(self, name):
        a = self.assistants[name]
        return host.Path(a.get("home", a.get("worktree", ""))).expanduser()

    def assistant_cwd(self, name) -> Path:
        if not self.managed(name) or not self.tier_of(name):
            return self.assistant_home(name)
        if (self.m.get("land") or {}).get("enabled") and self.tier_of(name) in ("exchange", "integration"):
            return self.session_dir(name)      # v5: those checkouts are retired; Kong reads diffs by command
        return self.tier_wt(self.tier_of(name))

    def session_dir(self, name):
        """The folder holding a session's ledger/ and scratchpad/."""
        tier = self.tier_of(name)
        if tier:
            return self.tier_dir(tier) / self.display(name)
        if name in self.assistants and self.managed(name):
            return self.tier_dir("design") / self.display(name)     # own home: records beside the leaders'
        if name in self.assistants:
            return self.assistant_home(name)
        return self.lane_dir(name)
