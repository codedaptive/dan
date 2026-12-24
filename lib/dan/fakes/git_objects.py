"""Git object storage for the in-memory repository. Trees use Git's byte ordering and framing."""
import fnmatch
import hashlib
import re
from dataclasses import dataclass, field
from pathlib import PurePosixPath

from dan.fakes.long_pathspec import long_pathspec
from dan.model.errors import GitError
from dan.model.git import Commit, Entry


def oid(kind, data):
    return hashlib.sha1(f"{kind} {len(data)}\0".encode() + data).hexdigest()


def selected(path, specs):
    def match(spec):
        if spec.startswith(":(icase,literal)"):
            return path.lower() == spec.removeprefix(":(icase,literal)").lower()
        spec = spec.removeprefix(":(glob)").rstrip("/")
        return (spec == "." or path.startswith(spec + "/") or fnmatch.fnmatchcase(path, spec)
                or (spec.startswith("**/") and fnmatch.fnmatchcase(path, spec[3:])))
    specs = [long_pathspec(s) for s in specs]
    included = [s for s in specs if not s.startswith(":(exclude)")]
    return (not included or any(map(match, included))) and not any(
        match(s.removeprefix(":(exclude)")) for s in specs if s.startswith(":(exclude)"))


@dataclass
class Checkout:
    path: str
    branch: str | None = "refs/heads/main"
    detached: str = ""
    index: dict[str, bytes] = field(default_factory=dict)
    files: dict[str, bytes] = field(default_factory=dict)
    sparse: tuple[str, ...] = (".",)
    conflicts: list[str] = field(default_factory=list)
    operation: str | None = None
    merging: str | None = None
    missing: bool = False
    locked: bool = False


@dataclass
class Repository:
    root: str
    refs: dict[str, str] = field(default_factory=dict)
    commits: dict[str, Commit] = field(default_factory=dict)
    trees: dict[str, dict[str, Entry]] = field(default_factory=dict)
    blobs: dict[str, bytes] = field(default_factory=dict)
    settings: dict[str, str] = field(default_factory=dict)
    stashes: list[str] = field(default_factory=list)
    checkouts: dict[str, Checkout] = field(default_factory=dict)

    def __post_init__(self):
        self.checkouts[self.root] = Checkout(self.root)

    def store_tree(self, files):
        rows, subdirs = {}, {}
        for path, data in files.items():
            name, slash, rest = path.partition("/")
            if slash:
                subdirs.setdefault(name, {})[rest] = data
            else:
                key = oid("blob", data)
                self.blobs[key] = data
                rows[name] = Entry("100644", "blob", key)
        for name, children in subdirs.items():
            rows[name] = Entry("040000", "tree", self.store_tree(children))
        raw = bytearray()
        ordered = {}
        for name in sorted(rows, key=lambda n: n + ("/" if n in subdirs else "")):
            entry = ordered[name] = rows[name]
            raw.extend(f"{entry.mode.lstrip('0')} {name}\0".encode() + bytes.fromhex(entry.oid))
        key = oid("tree", raw)
        self.trees[key] = ordered
        return key

    def walk(self, tree, recursive=True, directories=False, prefix=""):
        if tree not in self.trees:
            raise GitError(f"unknown tree {tree}")
        for name, entry in self.trees[tree].items():
            path = prefix + name
            if entry.kind == "tree":
                if directories or not recursive:
                    yield path, entry
                if recursive:
                    yield from self.walk(entry.oid, True, directories, path + "/")
            elif not directories:
                yield path, entry

    def resolve(self, checkout, revision):
        rev, colon, path = revision.partition(":")
        name, suffix = re.match(r"([^~^]*)(.*)", rev).groups()
        if name == "HEAD":
            key = self.refs.get(checkout.branch, checkout.detached)
        elif name == "MERGE_HEAD":
            key = checkout.merging
        else:
            key = next((self.refs[p + name] for p in ("", "refs/heads/", "refs/tags/", "refs/remotes/")
                        if p + name in self.refs), name)
        if key not in self.commits and key not in self.trees and key not in self.blobs:
            matches = [k for store in (self.commits, self.trees, self.blobs)
                       for k in store if key and len(key) >= 4 and k.startswith(key)]
            if len(matches) != 1:
                raise GitError(f"unknown revision {revision}")
            key = matches[0]
        while suffix:
            part = re.match(r"\^(?:\{(commit|tree)\}|(\d*))|~(\d*)", suffix)
            if not part:
                raise GitError(f"invalid revision {revision}")
            suffix = suffix[part.end():]
            kind, parent, depth = part.groups()
            if kind == "tree" and key in self.trees:
                continue
            if key not in self.commits:
                raise GitError(f"expected a commit {revision}")
            if kind == "tree":
                key = self.commits[key].tree
            elif not kind:
                try:
                    if depth is not None:
                        for _ in range(int(depth or 1)):
                            key = self.commits[key].parents[0]
                    elif parent != "0":
                        key = self.commits[key].parents[int(parent or 1) - 1]
                except IndexError as e:
                    raise GitError(f"missing parent {revision}") from e
        if colon:
            if key in self.commits:
                key = self.commits[key].tree
            for name in PurePosixPath(path).parts:
                if name not in self.trees.get(key, {}):
                    raise GitError(f"missing path {path}")
                key = self.trees[key][name].oid
        return key

    def reachable(self, tips, first_parent=False):
        pending = list(tips)
        seen = set()
        while pending:
            key = pending.pop()
            if key in seen:
                continue
            if key not in self.commits:
                raise GitError(f"expected commit {key}")
            seen.add(key)
            parents = self.commits[key].parents
            pending.extend(parents[:1] if first_parent else parents)
        return seen

    def copy_history(self, source, tip):
        for key in source.reachable([tip]):
            commit = self.commits[key] = source.commits[key]
            self.store_tree({path: source.blobs[entry.oid] for path, entry in source.walk(commit.tree)})
