from __future__ import annotations

from pathlib import Path

from dan.landing.approval.records import approval_files, approval_order
from dan.landing.documents.docs_cut import docs_cut
from dan.landing.documents.squash import squash_source
from dan.landing.folders.changes import live_cwd_pid, own_work_tree, uncommitted
from dan.landing.folders.checkpoint_remote import checkpoint_remote
from dan.landing.folders.contained_in_tip import contained_in_tip
from dan.landing.folders.folder_present import folder_present
from dan.landing.folders.forget_missing import forget_missing
from dan.landing.folders.git_error_reason import git_error_reason
from dan.landing.folders.local_remote import LocalRemote
from dan.landing.folders.missing_remote import MissingRemote
from dan.landing.folders.remote_outcome import remote_outcome
from dan.landing.folders.remove import remove_request_tree
from dan.landing.folders.request_worktree import request_worktree
from dan.landing.folders.retirement import retire_request
from dan.landing.folders.save_push_checkpoint import NOT_PUSHED
from dan.landing.folders.zone_push import KEPT
from dan.landing.folders.zone_push_fault import zone_push_fault
from dan.landing.shared.commands import git
from dan.landing.shared.records import open_records
from dan.manifest.checkpoint_remote import checkpoint_remote as named_remote
from dan.model.errors import GitError, JjError, ProcessError
from dan.model.text_without_credentials import text_without_credentials
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


class _NotReadBack(Exception):
    def __init__(self, owner: str, reason: str) -> None:
        super().__init__(reason)
        self.owner = owner


def close_docs_folders(ports: LandingPorts, team: Team) -> int:
    """Close each live docs cut named docs-* whose approved docs commit is on base as the checkpoint remote reads back,
    and remove its folder. Exit 0: every one is closed, or there is none; 6: one is kept, named, and stays live for the
    next run; 7: base was not read back (one fault line) and nothing is closed."""
    records = [rec for _, rec in open_records(ports, team)
               if docs_cut(rec) and rec.get("wo", "").startswith("docs-")]
    if not records:
        return 0
    base = team.m.get("base", "main")
    remote = named_remote(team.m) or "local"
    try:
        tip = _read_back(ports, team, remote, base)
    except _NotReadBack as error:
        reason = text_without_credentials(f"docs-close-read-back {remote} {base}: {error}")
        zone_push_fault(ports, team, error.owner, reason)
        ports.emit(reason)
        for rec in records:
            ports.emit(f"kept {rec['wo']}: {base} not read back")
        return NOT_PUSHED
    evidence = {"branch": base, "remote": text_without_credentials(remote), "read_back": tip}
    closed = [_close(ports, team, rec, evidence) for rec in records]
    return 0 if all(closed) else KEPT


def _read_back(ports: LandingPorts, team: Team, remote: str, base: str) -> str:
    """Base's tip on the checkpoint remote, or in the team's repo when the manifest turns the remote off."""
    ref = f"refs/heads/{base}"
    history, repo = ports.git_history, str(team.repo)
    try:
        if checkpoint_remote(ports, team) is None:
            held = history.refs(repo, (ref,)).get(ref)
        else:
            held = history.remote_refs(repo, remote, (ref,)).get(ref)
    except LocalRemote as error:
        raise _NotReadBack("creator", f"the remote is on this machine: {error}") from error
    except MissingRemote as error:
        raise _NotReadBack("creator", f"{error.label}: no such remote") from error
    except GitError as error:
        reason = git_error_reason(error)
        raise _NotReadBack("creator" if remote_outcome(reason) == "unreachable" else "land", reason) from error
    if not held:
        raise _NotReadBack("land", f"{remote} holds no such branch")
    return held


def _close(ports: LandingPorts, team: Team, rec: dict, evidence: dict) -> bool:
    """Close one docs request and retire its record, or name why it is kept and leave the record live."""
    wo, base, tip = rec["wo"], evidence["branch"], evidence["read_back"]
    approvals = [record for _, record in approval_files(ports, team) if record.get("zone") == f"docs:{wo}"]
    if not approvals:
        ports.emit(f"kept {wo}: no docs approval")
        return False
    approved = max(approvals, key=approval_order)["commit_id"]
    if not contained_in_tip(ports, team, rec, approved, tip):
        ports.emit(f"kept {wo}: {approved} is not on {base} at {tip}")
        return False
    closed = {"approved_commit": approved, **evidence}
    if not folder_present(ports, Path(rec["tree"])):
        closed["folder"] = "already removed"
    if reason := _keep_reason(ports, team, rec, approved, tip):
        reason = text_without_credentials(" ".join(reason.split()))
        ports.emit(f"kept {wo}: {reason}")
        zone_push_fault(ports, team, f"coord-{rec['zone']}", f"docs-close-kept {wo}: {reason}")
        return False
    rec["closed"] = closed
    ports.emit(f"closed {wo}: {base} {tip} holds {approved}")
    retire_request(ports, team, rec, "docs-close", quiet=True)
    return True


def _head_landed(ports: LandingPorts, team: Team, rec: dict, approved: str, tip: str) -> bool:
    """Whether tip holds the folder's HEAD, or the approved squash was made from it."""
    head = git(ports, rec["tree"], "rev-parse", "HEAD").stdout.strip()
    if contained_in_tip(ports, team, rec, head, tip):
        return True
    try:
        source = squash_source(*ports.commit_header(team.repo, approved))
    except ValueError:
        return False
    return not git(ports, team.repo, "merge-base", "--is-ancestor", head, source, check=False).returncode


def _keep_reason(ports: LandingPorts, team: Team, rec: dict, approved: str, tip: str) -> str | None:
    """Remove the folder, or say why it stays."""
    tree = Path(rec["tree"])
    try:
        if not folder_present(ports, tree):
            forget_missing(ports, team, rec, tree)
            return None
        if not own_work_tree(ports, tree):
            return f"cannot check for changes in {tree}"
        if dirty := uncommitted(ports, rec, except_records=True):
            return f"unsaved changes: {dirty}"
        if pid := live_cwd_pid(ports, tree):
            return f"an active holder uses it (pid {pid})"
        if not _head_landed(ports, team, rec, approved, tip):
            return f"it holds a commit after its docs squash {approved}"
        request_worktree(ports, team.repo, tree, rec["zone"], rec["workspace"])
        remove_request_tree(ports, team, rec, drop=True)
    except (JjError, OSError, ProcessError) as error:
        return str(error) or repr(error)
    except SystemExit:
        return f"{tree} is still there"
    return None
