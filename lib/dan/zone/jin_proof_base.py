"""Use Dan's recorded comparison point for Jin on managed worktrees."""
import json
from pathlib import Path

from dan.manifest.reader import uses_jin
from dan.manifest.team_root import team_root_real
from dan.model.errors import GitError
from dan.paths.env_name import env_name
from dan.zone.commit_own_base import commit_own_base
from dan.zone.configured_manifest import configured_manifest


def jin_proof_base(root: Path, *, ports) -> str | None:
    # This lookup runs only after Jin selection. Never silently drop back to HEAD
    # when the manifest disappears between selection and submission.
    root = ports.files.resolve(root)
    if root.parent.parent.name == "wo":
        expected = root.parents[2]
    elif root.parent.name == "zwt":
        expected = root.parents[1]
    elif root.name == "jj-integration":
        expected = root.parent
    else:
        return None
    manifest = configured_manifest(ports.env, ports=ports)
    if not manifest or not uses_jin(manifest):
        raise ValueError(f"cannot verify Jin worktree_root for {root}")
    path = ports.files.expanduser(ports.env[env_name("CODETEAM_MANIFEST")])
    stem = Path(ports.files.realpath(path)).stem
    location = team_root_real(manifest, stem, ports.files.expanduser, ports.files.realpath)
    if not location or Path(location) != expected:
        raise ValueError(f"cannot match configured worktree_root for {root}")
    home = expected
    repo = str(root)
    git = ports.wuji_git
    if root.parent.parent == home / "wo":
        record = home / "land" / "wo" / (root.name + ".json")
        info = json.loads(ports.files.read_text(record))
        tree = info.get("tree") if isinstance(info, dict) else None
        if (not isinstance(tree, str) or not tree or ports.files.resolve(Path(tree)) != root
                or info.get("zone") != root.parent.name):
            raise ValueError(f"mismatched work order {record}")
        boundary = info.get("zone_boundary") or info.get("base")
        if not isinstance(boundary, str) or not boundary:
            raise ValueError(f"missing comparison base in {record}")
        base = commit_own_base(root, info, boundary, git)
        if not git.is_ancestor(repo, base, "HEAD"):
            raise ValueError(f"work order base {base} is outside HEAD history")
        return base
    if root.parent == home / "zwt" or root == home / "jj-integration":
        branch = manifest.get("base", "main")
        if not branch:
            raise ValueError("missing team base branch")
        bases = git.merge_bases(repo, "HEAD", "refs/heads/" + branch, first=True)
        if not bases:
            raise GitError(f"no common base with {branch}")
        return bases[0]
    return None
