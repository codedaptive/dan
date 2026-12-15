import json
import os
import tomllib
from pathlib import Path

from dan.landing.reach.paths import changed_files
from dan.landing.review.history import own_base
from dan.landing.shared.commands import git, out
from dan.model.errors import GitError, ProcessError
from dan.ports.landing import LandingPorts

# A lock file and the manifest it is generated from (made_stale, D431).
LOCK_MANIFESTS = {"Cargo.lock": "Cargo.toml", "Package.resolved": "Package.swift", "package-lock.json": "package.json",
                  "yarn.lock": "package.json", "pnpm-lock.yaml": "package.json", "uv.lock": "pyproject.toml",
                  "poetry.lock": "pyproject.toml", "go.sum": "go.mod"}


# What a lock records from its manifest (lock_inputs, D441). Package.swift is code and go.mod is nearly all inputs:
# with no list here, the whole text counts.
LOCK_INPUTS = {
    "Cargo.toml": ("package.name", "package.version", "dependencies", "dev-dependencies", "build-dependencies",
                   "target", "patch", "replace", "workspace.members", "workspace.exclude", "workspace.dependencies",
                   "workspace.package.version"),
    "pyproject.toml": ("project.name", "project.version", "project.requires-python", "project.dependencies",
                       "project.optional-dependencies", "dependency-groups", "tool.uv", "tool.poetry.name",
                       "tool.poetry.version", "tool.poetry.dependencies", "tool.poetry.dev-dependencies",
                       "tool.poetry.group", "tool.poetry.extras", "tool.poetry.source"),
    "package.json": ("name", "version", "license", "bin", "engines", "os", "cpu", "workspaces", "dependencies",
                     "devDependencies", "optionalDependencies", "peerDependencies", "peerDependenciesMeta",
                     "bundleDependencies", "bundledDependencies", "overrides", "resolutions", "pnpm"),
}


def lock_inputs(name: str, text: str | None):
    """The parts of a manifest named `name` that its lock records (LOCK_INPUTS), to compare two versions: a
    description, say, is not one. None for no manifest; the whole text for a manifest with no list or one that does
    not parse."""
    if text is None:
        return None
    keys = LOCK_INPUTS.get(name)
    if keys is None:
        return text
    try:
        data = json.loads(text) if name.endswith(".json") else tomllib.loads(text)
    except ValueError:
        return text

    def at(path):
        node = data
        for part in path.split("."):
            node = node.get(part) if isinstance(node, dict) else None
        return node
    return {key: at(key) for key in keys}


def made_stale(team, rec: dict, rewritten: list[str], *, ports: LandingPorts) -> list[str]:
    """The lock files among those a Stage 2 build rewrote that the work order made stale: its own changes include a
    manifest that feeds the lock, in the lock's folder or below it, and change what the lock records from it
    (lock_inputs) (Orc-Tessera #4210, D431: a crate joined the workspace with no lock entry, the build regenerated
    Cargo.lock, Stage 2 passed, and every lane's build has rewritten the promoted lock since). A lock that was already
    stale on integration stays a notice (restore_build_changes, D345), so one stale lock never fails every gate, and
    so does a manifest change the lock does not record, such as a description (codeteam-jj S-12, D441). Unreadable
    history fails nothing."""
    locks = [f for f in rewritten if os.path.basename(f) in LOCK_MANIFESTS]
    if not locks:
        return []
    tree = rec["tree"]
    try:
        base = own_base(team, tree, ports=ports)
        own = changed_files(ports, tree, base)
    except (ports.command_error, GitError, ProcessError, OSError):
        return []

    def text_at(rev, f):
        shown = git(ports, tree, "show", f"{rev}:{f}", check=False)
        return shown.stdout if shown.returncode == 0 else None

    def changes_inputs(f):
        name = os.path.basename(f)
        return lock_inputs(name, text_at(base, f)) != lock_inputs(name, text_at("HEAD", f))

    def feeds(lock):
        folder = os.path.dirname(lock)
        return any(os.path.basename(f) == LOCK_MANIFESTS[os.path.basename(lock)]
                   and (not folder or f.startswith(folder + "/")) and changes_inputs(f) for f in own)
    try:
        return [lock for lock in locks if feeds(lock)]
    except OSError:
        return []


def changed_tracked(tree: str | Path, *, ports: LandingPorts) -> set[str]:
    """Committed files changed in the tree; none when git cannot read it (the restore must never fail a gate)."""
    if not ports.files.is_dir(Path(tree)):
        return set()
    try:
        r = git(ports, tree, "diff", "--name-only", "HEAD", check=False)
    except OSError:
        return set()
    return set(r.stdout.splitlines()) if r.returncode == 0 else set()


def restore_build_changes(rec: dict, before: set[str], *, ports: LandingPorts) -> list[str]:
    """Put back committed files a Stage 2 build changed: a cargo build rewrites a stale Cargo.lock, and the change
    then stops `git merge integration` in the tree, or a set's checkout back to its branch (tessera #3945,
    2026-11-12: r24-vcs-tools-switch's merge failed with no conflict to act on). Landing takes the commit, never the
    tree, so nothing the build wrote could land; files changed before the batch are left alone."""
    changed = sorted(changed_tracked(rec["tree"], ports=ports) - before)
    if changed:
        git(ports, rec["tree"], "checkout", "-q", "HEAD", "--", *changed)
        print(f"{rec['wo']}: the build changed {', '.join(changed)}, which the commit holds; restored as committed. "
              f"A build that rewrites a committed file means the file is stale at "
              f"{out(ports, rec['tree'], 'rev-parse', '--short=10', 'HEAD')}: the zone that owns it commits the regenerated one.")
    return changed
