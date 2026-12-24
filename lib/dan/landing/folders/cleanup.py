from __future__ import annotations

from pathlib import Path

from dan.landing.findings.fix_forward import fix_forward
from dan.landing.folders.keep_joined_tip import keep_joined_tip
from dan.landing.folders.remove import remove_request_tree
from dan.landing.folders.request_worktree import request_worktree
from dan.landing.folders.retirement import retire_request
from dan.landing.folders.wrong_branch import WrongBranch
from dan.landing.shared.cache import clean_dirs
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import children


def finish_joined_folder(ports: LandingPorts, team: Team, rec: dict) -> bool:
    """Retire the joined request only after removing its build output and folder."""
    tree = Path(rec["tree"])
    hint = f"; folder-remove {rec['wo']} removes it"
    try:
        request_worktree(ports, team.repo, tree, rec["zone"], rec["workspace"])
        if not ports.files.is_link(tree) and ports.files.is_dir(tree):
            names = clean_dirs(ports)
            for entry in children(tree, ports=ports):
                if entry.name in names and not ports.files.is_link(entry) and ports.files.is_dir(entry):
                    ports.files.remove_tree(entry)
        if ports.files.exists(tree) or ports.files.is_link(tree):
            keep_joined_tip(ports, team, rec)
            remove_request_tree(ports, team, rec, drop=True)
    except WrongBranch as e:
        reason, hint = str(e), ""
    except (JjError, OSError) as e:
        reason = str(e)
    except SystemExit:
        reason = f"{tree} not removed"
    else:
        retire_request(ports, team, rec, "join", quiet=True)
        return True
    wo = rec["wo"]
    ports.emit(f"kept {wo}: {reason}{hint}", file=ports.stderr())
    remedy = (f"save or discard its uncommitted work, then folder-remove {wo} --force removes the folder" if hint
              else "folder-remove refuses a folder on another branch, so put it right by hand")
    try:
        fix_forward(
            ports, team, by="kept-folder", key=wo, commit=rec.get("base"), owner=rec["zone"], where=str(tree),
            what=f"kept {wo}: {reason}", kind="other", why=f"{wo} joined but its folder {tree} was kept: {reason}",
            fix=f"no squash fixes it: {remedy}, then drop this finding with finding-drop",
        )
    except OSError as e:
        ports.emit(f"kept {wo}: finding not filed: {e}", file=ports.stderr())
    return False
