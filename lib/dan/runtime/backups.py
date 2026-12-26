from __future__ import annotations

from dan.model.text_without_credentials import text_without_credentials
from dan.model.without_credentials import without_credentials
from dan.paths.is_zone_head import is_zone_head
from dan.runtime.backup_remote import backup_remote
from dan.runtime.mirror_target import mirror_target
from dan.runtime.git import git, git_error_line

from .resources import Resources


class Backups(Resources):
    def local_leftovers(self, t, local, ok):
        return sorted(b for b in local if not ok(b) and not is_zone_head(b))

    def remote_backup_warning(self, t, repo, name):
        heads = mirror_target(self.ports, t)
        backup, _ = backup_remote(self.ports, t, create=False)
        targets = {}
        for remote, ref in ((heads, f"refs/heads/{name}"), (backup, f"refs/backup/{name}")):
            if remote:
                targets.setdefault(remote, []).append(ref)
        for remote, wanted in targets.items():
            r = git(self.ports, repo, "ls-remote", remote, *wanted, check=False)
            if r.returncode:
                continue
            listed = {fields[1] for fields in map(str.split, r.stdout.splitlines()) if len(fields) == 2}
            found = [ref for ref in wanted if ref in listed]
            if found:
                shown = without_credentials(remote)
                self.warn(f"{shown} has a backup of {name} at {', '.join(found)}; {self._delete_hint(shown, name, found)}")

    @staticmethod
    def _delete_hint(remote, name, found):
        push = f"git push {remote} --delete refs/backup/{name}"
        if found == [f"refs/heads/{name}"]:
            return "delete it on GitHub when you no longer want it"
        if found == [f"refs/backup/{name}"]:
            return f"delete it with: {push}"
        return (
            f"delete refs/heads/{name} on GitHub when you no longer want it, and delete refs/backup/{name} with: {push}"
        )

    def sweep_backups(self, t, repo, remote=None) -> dict:
        """{branch: sha} of the mirror's refs/backup/<branch> copies (a refs/backup/branches/<b> copy has the key
        branches/<b>, a refs/backup/req/<zone>/rwt-<name> copy the key req/<zone>/rwt-<name>), for
        sweep_landed_branches and drop_request_branches. When the mirror is off, return {} without calling git.
        A failed read warns and returns {}, so the sweep deletes no backup it could not see."""
        if remote is None:
            remote, _ = backup_remote(self.ports, t, create=False)
        if not remote:
            return {}
        r = git(self.ports, repo, "ls-remote", remote, "refs/backup/*", check=False)
        if r.returncode:
            self.warn(text_without_credentials(f"backup mirror not read ({git_error_line(r)}); none deleted there"))
            return {}
        return {ref.replace("refs/backup/", "", 1): sha for sha, ref in (l.split() for l in r.stdout.splitlines() if l)}
