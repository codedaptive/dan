from __future__ import annotations

import fnmatch
import json
import sys
from pathlib import Path
from typing import Protocol

from dan.manifest.landing import land_v55, landing, landing_branch
from dan.runtime.backup_remote import backup_remote
from dan.runtime.git import branch_exists, clean_git_locks, common_dir, git, head_branch

from .resources import Resources


class _LandingTeam(Protocol):
    """What refuse_landing_checkout reads of a team (bin/codeteam's Team)."""

    repo: Path
    integration: str


class _V55Team(Protocol):
    """What v55_provision and its _Plan read of a team (bin/codeteam's Team)."""

    repo: Path
    base: str
    integration: str
    m: dict

    @property
    def lab(self) -> bool: ...


class _Plan:
    """What cmd_init does differently for a v55 team; truthy, so cmd_init can test the plan itself."""

    def __init__(self, session, t: _V55Team) -> None:
        self.session = session
        self._t = t

    def branch_line(self, team) -> None:
        """Integration's branch from the base and its backup; a lab has no branch line."""
        if self._t.lab:
            return
        self.session.ensure_branch(self._t, team, self._t.integration, self._t.base)
        self.session.backup(self._t, self._t.integration)

    def standing_worktree(self, rec) -> bool:
        """Whether the lane gets a standing worktree: every lane but a zone-folder lane."""
        return not self.session._zone_folder_lane(self._t, rec)


class Worktrees(Resources):

    def refuse_landing_checkout(self, t: _LandingTeam, branch: str, repo: Path) -> None:
        """Exit when a landing team's worktree of its own repository would be on integration or the landing branch."""
        if landing(t) and repo == t.repo and branch in (t.integration, landing_branch(t)):
            sys.exit(
                f"refusing a worktree on '{branch}': codeteam-land moves that branch and refuses every "
                "queue-run while a worktree holds it"
            )

    @staticmethod
    def v55_mirror(t, remote, local, allow, lines, target):
        """Return the mirror lookup, sorted remote leftover candidates and backup lag predicate.
        Compare zone/* on refs/backup even after a rewrite. Other branches use refs/heads
        for the base, branch_keep and allow globs, otherwise refs/backup. A differing backup
        counts as behind for any zone branch, but only for ancestors on other branches.
        branch_leftovers filters the candidates for team, work order and request refs."""
        backup = {
            ref.replace("refs/backup/", "", 1): sha
            for sha, ref in (l.split() for l in lines("ls-remote", target, "refs/backup/*"))
        } if target else {}
        heads_name = lambda b: (
            b == t.base or b in t.m.get("branch_keep", []) or any(fnmatch.fnmatch(b, g) for g in allow)
        )

        def mirror(b):
            return backup.get(b) if b.startswith("zone/") or not heads_name(b) else remote.get(b)

        extra_remote = sorted(
            [
                *(b for b in remote if not heads_name(b)),
                *(f"refs/backup/{b}" for b in backup if b not in local and not heads_name(b)),
            ]
        )

        def behind(b, local_sha):
            sha = backup.get(b)
            if sha is None or sha == local_sha:
                return False
            if b.startswith("zone/"):
                return True
            return not heads_name(b) and lines("merge-base", sha, local_sha) == [sha]

        return mirror, extra_remote, behind

    def v55_provision(self, t: _V55Team) -> _Plan | None:
        """None when [land] v55 is off; else the plan."""
        if not land_v55(t):
            return None
        return _Plan(self, t)

    def _codegraph_exe(self):
        """The codegraph CLI: CODETEAM_CODEGRAPH when set and non-empty, else the first codegraph on PATH. The override
        exists because bin/codeteam puts /opt/homebrew/bin first on PATH when it loads, so a test cannot shadow codegraph with a
        PATH stub; it is the same pattern as CODETEAM_CLAUDE_JSON and CODETEAM_WINDOWS."""
        return self.ports.env.get("CODETEAM_CODEGRAPH") or self.ports.which("codegraph")

    def backup(self, t, *branches, required=False):
        """Push each non-base branch to refs/backup/<branch> on the mirror.
        Restore with `git fetch <remote> 'refs/backup/*:refs/heads/restored/*'`."""
        target, reason = backup_remote(self.ports, t)
        if ":" in target.partition("/")[0]:
            if git(self.ports, t.repo, "ls-remote", target, check=False).returncode:
                reason = f"Backup mirror {target} is unreachable; nothing pushed."
                target = ""
        if not target:
            if required:
                sys.exit(reason or "this team keeps its branches local")
            if reason:
                self.warn(reason)
            return
        for b in branches:
            if b == t.base:
                continue
            r = git(self.ports, t.repo, "push", "-q", "--force", target, f"refs/heads/{b}:refs/backup/{b}", check=False)
            if r.returncode:
                self.warn(f"backup push of {b} failed: {r.stderr.strip()[-200:]}")

    def ensure_branch(self, t, team, name, start):
        if branch_exists(self.ports, t.repo, name):
            if git(self.ports, t.repo, "merge-base", "--is-ancestor", start, name, check=False).returncode:
                self.warn(f"branch {name} does not descend from {start}")
            self.say_line(f"branch {name}: kept")
            return
        git(self.ports, t.repo, "branch", name, start)
        self.remember(team, "created_branches", {"name": name, "repo": str(t.repo)})
        self.guard_push(t, name)
        self.say_line(f"branch {name}: created from {start}")

    def ensure_worktree(self, t, team, path: Path, branch, start=None, repo=None) -> bool:
        """LIFTED (create_worktree): an existing worktree is reused, never
        recreated. Adapted: the path must belong to the repository, and a
        repo-wide prune runs only when git reports stale metadata for this
        exact path -- other worktrees in flight are left alone.

        Every worktree is on a branch. An existing branch is checked out; a new
        one is cut from `start`. A landing team's integration or landing branch
        in its own repository is refused before anything is touched
        (refuse_landing_checkout): codeteam-land moves those branches."""
        repo = repo or t.repo
        self.refuse_landing_checkout(t, branch, repo)
        if self.ports.files.exists(path):
            if common_dir(self.ports, path) != common_dir(self.ports, repo):
                sys.exit(f"{path} exists and is not a worktree of {repo}")
            clean_git_locks(self, path)
            if head_branch(self.ports, path) != branch:
                self.warn(f"{path} is on '{head_branch(self.ports, path) or 'no branch'}', not {branch}")
            self.say_line(f"worktree {path.name}: reused")
            return False
        self.ports.files.ensure_folder(path.parent)
        new_branch = None
        if branch_exists(self.ports, repo, branch):
            args = ["worktree", "add", path, branch]
        else:
            args = ["worktree", "add", "-b", branch, path, start]
            new_branch = branch
        r = git(self.ports, repo, *args, check=False)
        if r.returncode and "missing but" in r.stderr:
            git(self.ports, repo, "worktree", "prune")  # LIFTED: prune before add
            r = git(self.ports, repo, *args, check=False)
        if r.returncode:
            sys.exit(f"git {' '.join(map(str, args))} failed:\n{r.stderr.strip()}")
        self.remember(team, "created_worktrees", {"path": str(path), "repo": str(repo)})
        if new_branch:
            self.remember(team, "created_branches", {"name": new_branch, "repo": str(repo)})
            if repo == t.repo:
                self.guard_push(t, new_branch)
        self.say_line(f"worktree {path.name}: created on {branch}")
        return True

    def guard_push(self, t, branch):
        if t.local_only:
            # Implicit `git push` on this branch goes to a remote that does not
            # exist and fails. Scoped to this branch; teardown removes it.
            git(self.ports, t.repo, "config", f"branch.{branch}.pushRemote", "codeteam-no-push")

    def make_session_folders(self, t, name, channel=True):
        """ledger/ (medium term, backed up) and scratchpad/ (short term, excluded
        from Time Machine) for one session."""
        led = t.ledger(name)
        self.ports.files.ensure_folder(led / "reports")
        self.ports.files.ensure_folder(led / "memory")
        if not self.ports.files.exists(led / "issues.md"):
            self.ports.files.write_text(led / "issues.md", "# Issues\n\n## Open\n\n## Closed\n")
        if channel:
            self.ports.touch(led / "channel.log")
        sp = t.scratchpad(name)
        if not self.ports.files.exists(sp):
            self.ports.mkdir(sp, parents=True)
            r = self.ports.run(["tmutil", "addexclusion", str(sp)], capture_output=True, text=True)
            if r.returncode:
                self.warn(f"Time Machine exclusion failed for {sp}: {r.stderr.strip()}")

    @staticmethod
    def remember(team, key, value):
        team.setdefault(key, [])
        if value not in team[key]:
            team[key].append(value)

    def unregister_codegraph(self, scopes, dry_run=False):
        """Unregister from CodeGraph every registered root that is, or lies under, one of the folders in scopes.
        The roots come from `project list --json` and each is removed exactly as listed, never a scope path blindly:
        CodeGraph resolves an unindexed path up to an indexed ancestor, so a blind remove could unregister a parent
        project. `project remove` does that resolution too, so a listed root with no index of its own under a
        registered, indexed folder outside the scopes would still unregister that folder; no team layout today puts a
        team's worktrees under one. Paths are compared resolved, since macOS /tmp and /var are symlinks. `project remove` deletes
        nothing on disk. With dry_run the list (read only) says what would go. Best effort: with no CLI, a CLI that
        cannot be started, a list that fails or is not JSON, or a failed remove, teardown carries on with a warning."""
        exe = self._codegraph_exe()
        if not exe:
            self.warn("CodeGraph: roots not unregistered (no codegraph on PATH)")
            return
        env = dict(self.ports.env, DO_NOT_TRACK="1")

        def run(*args):
            try:
                r = self.ports.run([exe, "project", *args], capture_output=True, text=True, env=env)
            except OSError as e:
                self.warn(f"CodeGraph: codegraph could not be started: {e}")
                return None
            if r.returncode:
                self.warn(f"CodeGraph: codegraph project {args[0]} failed: {(r.stderr or r.stdout).strip()}")
                return None
            return r

        listed = run("list", "--json")
        if not listed:
            return
        try:
            entries = json.loads(listed.stdout)
        except ValueError:
            self.warn("CodeGraph: codegraph project list --json did not print JSON; roots not unregistered")
            return
        folders = [self.ports.files.resolve(Path(s)) for s in scopes]
        for root in [e["root"] for e in entries if isinstance(e, dict) and "root" in e]:
            if not any(self.ports.files.resolve(Path(root)).is_relative_to(f) for f in folders):
                continue
            if dry_run:
                self.say_line(f"would unregister {root} from CodeGraph")
            elif run("remove", root):
                self.say_line(f"CodeGraph: unregistered {root}")
