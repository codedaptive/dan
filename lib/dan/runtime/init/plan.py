from __future__ import annotations

from dan.runtime.init.login_agents import login_agents
from dan.runtime.lanes import Lanes
from dan.runtime.roles_landing import land_cmd

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol

from dan.manifest.landing import landing
from dan.ports.session import RuntimePorts, Session
from dan.runtime.git import (
    git,
    head_branch,
)


class _TierTeam(Protocol):
    """What init_tiers reads of a team (bin/codeteam's Team)."""

    def tiers(self) -> list[str]: ...


def init_tiers(t: _TierTeam, plan: object) -> list[str]:
    """["design"] when cmd_init has a landing plan or [land] is enabled; else t.tiers()."""
    if plan or landing(t):
        return ["design"]
    return t.tiers()


class _InitTeam(Protocol):
    """What init_worktrees reads of a team (bin/codeteam's Team)."""
    pins: Mapping

    @property
    def lab(self) -> bool: ...

    def tier_wt(self, tier: str) -> Path: ...

    def tier_branch(self, tier: str) -> str: ...

    def pin_path(self, name: str) -> Path: ...

    def pin_branch(self) -> str: ...


def init_worktrees(session: Session, t: _InitTeam, team: Mapping, chosen: Mapping, plan: object) -> list[tuple[Path, str]]:
    """Each worktree cmd_init would create, with its branch; the lanes are the recorded ones with chosen merged in,
    since the dry run returns before cmd_init records them. The lane and pin lists mirror cmd_init's loops, which
    interleave other steps per worktree, so a change to which worktrees cmd_init creates changes this list too."""
    ports = session.ports
    tiers = [(t.tier_wt(x), t.tier_branch(x)) for x in init_tiers(t, plan)[1:]]
    lanes = [(Lanes.lane_wt(session, t, n, r), Lanes.lane_branch(t, n, r)) for n, r in {**team["lanes"], **chosen}.items()
             if not plan or plan.standing_worktree(r)]
    pins = [(Path(rec["path"]) if (rec := team.get("pins", {}).get(name)) else t.pin_path(name), t.pin_branch())
            for name in t.pins]
    return [(path, branch) for path, branch in [*tiers, *lanes, *pins] if not ports.files.exists(path)]


class _LaneTeam(Protocol):
    """What lane_start reads of a team (bin/codeteam's Team)."""
    integration: str

    @property
    def lab(self) -> bool: ...

    @property
    def target(self) -> str: ...


def lane_start(t: _LaneTeam, rec: Mapping) -> str:
    """Where cmd_init cuts a lane's worktree. A ref lane keeps its ref. With [land] enabled the branch line has
    no exchange, so a lane is cut from integration; a lab has no integration branch and takes its push-up target,
    the base. Without it a lane is cut from its push-up target (Team.target: exchange, or a lab's base)."""
    if rec.get("ref"):
        return rec["ref"]
    if landing(t) and not t.lab:
        return t.integration
    return t.target


class _RepoBase(Protocol):
    """What detached_on_base reads of a team: its base checkout and its base branch's name."""
    repo: Path
    base: str


def detached_on_base(ports: RuntimePorts, t: _RepoBase) -> bool:
    """True when t.repo's HEAD is detached on refs/heads/<t.base>'s commit or an ancestor of it; False otherwise,
    including when the base branch or HEAD names no commit."""
    if head_branch(ports, t.repo) != "":
        return False
    base = _commit(ports, t.repo, f"refs/heads/{t.base}")
    head = _commit(ports, t.repo, "HEAD")
    return bool(base and head) and \
        git(ports, t.repo, "merge-base", "--is-ancestor", head, base, check=False).returncode == 0


def _commit(ports: RuntimePorts, repo: Path, ref: str) -> str:
    """The full sha ref names, or "" when it names no commit."""
    r = git(ports, repo, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}", check=False)
    return r.stdout.strip() if r.returncode == 0 else ""


def init_plan(session: Session, t, new: bool) -> list[str]:
    """The --dry-run lines for init's steps from docs/new-team.md (hand steps, detaching a landing team's
    checkout that is on the base, agents, designer homes, land's entries, the herdr plugin listing, login agents, HALTED,
    check-team), in the order cmd_init runs them, except HALTED, which cmd_init writes before land's entries.
    The agents line names agents-bundle at the tool root when the manifest has no claude_source and that folder
    exists, since install_catalog then leaves the install to seed_claude_home; otherwise it names generate.py."""
    ports = session.ports
    bundle = ports.checkout / "agents-bundle"
    designers = [t.assistant_home(n) for n, a in t.assistants.items()
                 if a.get("role") == "designer" and not t.managed(n)]
    return ["  would check the hand steps: mission, repo and gh, ~/.claude settings",
            *([f"  would detach {t.repo} at the tip of {t.base}"]
              if landing(t) and head_branch(ports, t.repo) == t.base else []),
            (f"  would install the agents from {bundle} (no claude_source)" if not t.claude_source and ports.files.is_dir(bundle)
             else f"  would run generate.py {t.manifest.stem} --install {t.root}"),
            *(f"  would make the designer's home {home}" for home in designers if not ports.files.exists(home)),
            *(f"  would run {land_cmd(session, t)} {' '.join(verb)}" for verb in land_entries(t)),
            f"  would add {t.manifest} to the herdr plugin's teams.toml",
            *(f"  would write {path}" for path, _ in login_agents(ports, t.manifest)),
            *([f"  would write {t.home / 'HALTED'}"] if new else []),
            f"  would run codeteam-check-team {t.manifest}"]


def land_entries(t) -> list[list[str]]:
    """The codeteam-land verbs init runs for docs/new-team.md step 10a, in order: none unless [land] enabled = true;
    then ensure-ccwuji, install-hook, alpha-install and service install. alpha-install is listed for every landing
    team because land itself decides whether the team has a validation tier."""
    if not landing(t):
        return []
    return [["ensure-ccwuji"], ["install-hook"], ["alpha-install"], ["service", "install"]]
