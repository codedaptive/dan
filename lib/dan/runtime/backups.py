from __future__ import annotations

from dan.manifest.landing import landing
from dan.runtime.git import git, git_error_line

from .resources import Resources


class Backups(Resources):
    def local_leftovers(self, t, local, ok):
        """The local branches outside the rule (not ok), sorted, for branch_leftovers; a landing team's zone/<zone> is
        never one: its landing script moves those."""
        lands = landing(t)
        return sorted(b for b in local if not ok(b) and not (lands and b.startswith("zone/")))

    def remote_backup_warning(self, t, repo, name):
        """Warn, for cmd_teardown, when origin still holds a copy of branch name. A landing team copies a branch to
        refs/backup/<name>, and a refs/heads copy may still be there, so both are looked for."""
        if not landing(t):
            if git(self.ports, repo, "ls-remote", "--exit-code", "--heads", "origin", name, check=False).returncode == 0:
                self.warn(f"origin has a backup of {name}; delete it on GitHub when you no longer want it")
            return
        wanted = (f"refs/heads/{name}", f"refs/backup/{name}")
        r = git(self.ports, repo, "ls-remote", "origin", *wanted, check=False)
        if r.returncode != 0:
            return
        listed = {fields[1] for fields in map(str.split, r.stdout.splitlines()) if len(fields) == 2}
        found = [ref for ref in wanted if ref in listed]
        if found:
            self.warn(f"origin has a backup of {name} at {', '.join(found)}; {self._delete_hint(name, found)}")

    @staticmethod
    def _delete_hint(name, found):
        # GitHub lists refs/heads copies as branches but not refs/backup ones, so a backup copy gets the push command.
        push = f"git push origin --delete refs/backup/{name}"
        if found == [f"refs/heads/{name}"]:
            return "delete it on GitHub when you no longer want it"
        if found == [f"refs/backup/{name}"]:
            return f"delete it with: {push}"
        return (
            f"delete refs/heads/{name} on GitHub when you no longer want it, and delete refs/backup/{name} with: {push}"
        )

    def sweep_backups(self, t, repo) -> dict:
        """{branch: sha} of origin's refs/backup/<branch> copies (a refs/backup/branches/<b> copy has the key
        branches/<b>, a refs/backup/req/<zone>/rwt-<name> copy the key req/<zone>/rwt-<name>), for
        sweep_landed_branches and drop_request_branches with [land] enabled; {} with no git call without it. A failed
        read warns and returns {}, so the sweep deletes no backup it could not see."""
        if not landing(t):
            return {}
        r = self.ports.run(["git", "-C", repo, "ls-remote", "origin", "refs/backup/*"], capture_output=True, text=True)
        if r.returncode:
            self.warn(f"GitHub backups not read ({git_error_line(r)}); none deleted there")
            return {}
        return {ref.replace("refs/backup/", "", 1): sha for sha, ref in (l.split() for l in r.stdout.splitlines() if l)}
