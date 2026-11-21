from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


class _TeamPaths:
    """Team's files and folders per session (ledger, channels, inboxes), pins, units, links and commands. A base of Team (Team.py), kept in its own file to keep each small."""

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
        v = str(value).replace("{root}", str(self.root)).replace("{home}", str(self.home))
        return str(host.Path(v).expanduser()) if v.startswith("~") else v

    def pin_dir(self, name):
        return self.root / name

    def pin_branch(self):
        return f"pin/{self.product}"

    def pin_path(self, name, ref=None):
        x = self.pins[name]
        repo = host.Path(x["repo"]).expanduser()
        return self.pin_dir(name) / f"{host.repo_name_of(repo)}-{host.short(ref or x['ref'])}-pin"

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
        return f"{host.TOOL} {verb} {self.manifest}"

    def profile_of(self, name):
        return self.profiles["leadership" if name in self.staff() else "workcrew"]

    def restart_file(self):
        return self.root / "restart-orchestrator.command"
