from __future__ import annotations

from pathlib import Path

from dan.manifest.landing import land_v55
from dan.model.errors import ProcessError
from dan.model.files import record_text
from dan.ports.session import WorktreePorts

from .resources import Resources

SKILLS_MARK = "team skills linked into a tracked .claude/skills"


def link_team_skills(ports: WorktreePorts, tree, skills_home):
    """When the repo tracks its own .claude/skills (codegraph's fork: upstream's add-lang and agent-eval), the team's
    skills cannot be one link over the folder: each is linked into it by name, a name already there is left alone,
    and each link is kept out of git by the repo's info/exclude. A link git would still see (a .gitignore of the
    repo's un-ignores it) is removed again, never left to be committed. Returns (linked, refused) names. Never raises
    (2026-11-09: codegraph's sessions and work order trees had none of the team's skills)."""
    files = ports.files
    linked, refused = [], []
    try:
        d = Path(tree) / ".claude" / "skills"
        home = Path(skills_home)
        if not files.is_dir(d) or files.is_link(d) or not files.is_dir(home):
            return linked, refused
        names = [
            name for name in sorted(files.list_folder(home)) if not name.startswith(".") and files.is_dir(home / name)
        ]
        todo = [n for n in names if not files.exists(d / n) and not files.is_link(d / n)]
        if not todo:
            return linked, refused
        common = ports.proc.run(
            ["git", "-C", str(tree), "rev-parse", "--path-format=absolute", "--git-common-dir"],
            stdin=None,
        )
        gd = record_text(common.stdout, "strict").strip()
        if not gd:
            return linked, refused
        ex = Path(gd) / "info" / "exclude"
        files.ensure_folder(ex.parent)
        text = files.read_text(ex) if files.exists(ex) else ""
        want = [f"/.claude/skills/{n}" for n in names if f"/.claude/skills/{n}\n" not in text]
        if want:
            if "# " + SKILLS_MARK not in text.splitlines():
                text = text.rstrip("\n") + ("\n" if text.strip() else "") + "# " + SKILLS_MARK + "\n"
            files.write_text(ex, text + "".join(w + "\n" for w in want))
        for n in todo:
            files.symlink(d / n, home / n)
            r = ports.proc.run(
                ["git", "-C", str(tree), "check-ignore", "-q", f".claude/skills/{n}"], capture="inherit", stdin=None
            )
            if r.returncode == 0:
                linked.append(n)
            else:
                files.remove(d / n)
                refused.append(n)
    except (OSError, ProcessError):
        pass
    return linked, refused


class Provision(Resources):
    def foreign_claude(self, d: Path) -> bool:
        if not self.ports.files.exists(d) or self.ours(d):
            return False
        return any(self.ports.files.exists(d / e) and not self.ports.files.is_link(d / e) for e in self.CLAUDE_ENTRIES)

    def link(self, dst: Path, src: Path, quiet=False) -> bool:
        """Make dst a symlink to src. True when it made or replaced the link; False when it was already
        right or a real file or folder is in place (that one is left alone, and warned about unless quiet)."""
        if self.ports.files.is_link(dst):
            if Path(self.ports.files.link_target(dst)) == src:
                return False
            self.ports.files.remove(dst)
        elif self.ports.files.exists(dst):
            if not quiet:
                self.warn(f"{dst} is a real file or folder; left in place")
            return False
        self.ports.files.symlink(dst, src)
        return True

    def ours(self, claude_dir: Path) -> bool:
        gi = claude_dir / ".gitignore"
        return self.ports.files.exists(gi) and self.ports.files.read_text(gi).strip() == "*"

    def provision_claude(self, t, launch_dir: Path, memory_dir: Path, quiet=False) -> bool:
        d = launch_dir / ".claude"
        changed = False
        if (
            self.ports.files.resolve(launch_dir) == self.ports.files.resolve(t.repo)
            and self.ports.files.exists(d)
            and not self.ours(d)
        ):
            linked, refused = self.link_team_skills(launch_dir, t.home / "claude" / "skills")
            if refused:
                self.warn(
                    f"{d}/skills: team skills not linked, the repo's .claude/.gitignore would show them: {', '.join(refused)}"
                )
            if not quiet:
                self.say_line(
                    f"{launch_dir.name}: its own .claude kept"
                    + (f"; team skills linked: {len(linked)}" if linked else "")
                )
            return bool(linked)
        reason = self.provision_refusal(launch_dir)
        if reason:
            if not quiet:
                self.warn(reason)
            return False
        if not self.ports.files.exists(d):
            self.ports.mkdir(d)
            changed = True
        gi = d / ".gitignore"
        if not self.ports.files.exists(gi):
            self.ports.files.write_text(gi, "*\n")
            changed = True
        for e in self.CLAUDE_ENTRIES:
            src = t.home / "claude" / e
            if e == "skills" and self.ports.files.is_dir(d / e) and not self.ports.files.is_link(d / e):
                linked, refused = self.link_team_skills(launch_dir, src)  # the repo tracks .claude/skills: link by name
                if refused:
                    self.warn(f"{d}/skills: team skills not linked, a .gitignore would show them: {', '.join(refused)}")
                changed |= bool(linked)
                continue
            if self.ports.files.exists(src):
                changed |= self.link(d / e, src, quiet)
        if not self.ports.files.exists(memory_dir):
            self.ports.mkdir(memory_dir, parents=True)
            changed = True
        changed |= self.link(d / "agent-memory", memory_dir, quiet)
        return changed

    def provision_refusal(self, launch_dir: Path) -> str | None:
        """Why provision_claude must leave launch_dir alone, or None when it may provision it: the folder does not
        exist."""
        if not self.ports.files.is_dir(launch_dir):
            return f"{launch_dir} does not exist; .claude not provisioned"
        return None

    def relink_claude(self, t, team):
        seen, changed = set(), []

        def run(d: Path, memory: Path, *, create=False):
            if (not create and not self.ports.files.is_dir(d)) or self.ports.files.resolve(d) in seen:
                return
            seen.add(self.ports.files.resolve(d))
            try:
                if create and not self.ports.files.exists(d):
                    self.ports.mkdir(d, parents=True)
                if self.provision_claude(t, d, memory, quiet=True):
                    changed.append(d.name)
            except OSError as e:
                self.warn(f"claude links: could not update {d / '.claude'}: {e}")

        for tier in t.tiers():
            run(t.tier_wt(tier), t.tier_dir(tier) / "agent-memory")
        for n in t.assistants:
            if t.managed(n) and not t.tier_of(n):
                home = t.assistant_home(n)
                if not self.foreign_claude(home / ".claude"):
                    run(home, t.ledger(n) / "memory")
            elif t.managed(n) and t.assistant_cwd(n) != t.tier_wt(t.tier_of(n)):
                run(t.assistant_cwd(n), t.tier_dir(t.tier_of(n)) / "agent-memory", create=True)
        for n, r in team["lanes"].items():
            run(self.lane_cwd(t, n, r), t.ledger(n) / "memory")
        if land_v55(t):
            for n in team["lanes"]:
                zone = t.root / "zwt" / n
                if not self.ports.files.exists(zone / ".claude") or self.ours(zone / ".claude"):
                    run(zone, t.ledger(n) / "memory")
        if changed:
            self.say_line("claude links: updated in " + ", ".join(changed))
