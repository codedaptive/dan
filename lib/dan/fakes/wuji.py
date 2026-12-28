"""An in-memory Wuji repository. Trees are immutable snapshots, folder edits are private until saved."""
import json
from copy import deepcopy
from dataclasses import dataclass, field
from hashlib import sha1
from pathlib import Path

from dan.fakes.clock import FakeClock
from dan.fakes.wuji_can_promote import wuji_can_promote
from dan.fakes.wuji_check_movers import wuji_check_movers
from dan.fakes.wuji_config import wuji_config
from dan.fakes.wuji_holds import wuji_holds
from dan.fakes.wuji_push_protected import wuji_push_protected
from dan.fakes.wuji_save_push import Checkpoint
from dan.model.errors import JjError, WujiRefused
from dan.model.history import Refusal
from dan.model.wuji import MIN_VERSION, PUBLISH_EVIDENCE, supported_version
from dan.paths.old_stored_names import OLD_STORED


def _ok(verb, outcome, **fields):
    return dict(verb=verb, ok=True, exit=0, outcome=outcome, lines=[], **fields)


def _refuse(verb, reason=Refusal.REFUSED, code=3, **fields):
    fields.setdefault("lines", [reason.value])
    raise WujiRefused(dict(verb=verb, ok=False, exit=code, outcome=reason.value, **fields))


def _merge(base, source, target):
    tree, conflicts = target.copy(), []
    for path in sorted(base.keys() | source.keys()):
        if source.get(path) == base.get(path):
            continue
        if target.get(path) not in (base.get(path), source.get(path)):
            conflicts.append(path)
        if path in source:
            tree[path] = source[path]
        else:
            tree.pop(path, None)
    return tree, conflicts


@dataclass
class _Folder:
    zone: str
    request: str | None
    paths: list
    base: str
    tip: str
    partners: list
    edits: dict = field(default_factory=dict)
    extra: list = field(default_factory=list)
    conflicts: list = field(default_factory=list)
    marked: bool = False
    checked: str | None = None


_DEFAULT_VERSION = ".".join(map(str, MIN_VERSION))


class FakeWuji:
    """One instance represents one repository, including its linked folders."""

    def __init__(self, clock: FakeClock, files=None, *, version=_DEFAULT_VERSION, git=None):
        self.clock = clock
        self.version = version
        self.trees = {}
        self.parents = {}
        self.protected = {}
        self.git = git
        self.checked_out = False
        self.config = None
        self.checkpoint_remote: str | None = None
        self.checkpoint = Checkpoint(self)
        self.subjects = {}
        self.needs = []
        self.renames = {}
        self.origin = self.integration = self._commit(dict(files or {}))
        self.paths = {}
        self.zones = {}
        self.joined = {}
        self.request_trees = {}
        self.bases = {}
        self.guard = None
        self.held = set()
        self.folders = {}
        self.squashes = {}
        self.squash_bases = {}
        self.evidence = {}
        self.landing_base = None
        self.pushed = None

    def _commit(self, tree, parents=(), message="work"):
        if self.git and self.config:
            repo = self.config[0]
            state = self.git.repositories[str(repo)]
            key = state.store_tree({path: text.encode() for path, text in tree.items()})
            oid = self.git.commit_tree(repo, key, parents, message)
        else:
            oid = sha1(repr((self.clock.now_ns(), len(self.trees), sorted(tree.items()))).encode()).hexdigest()
        self.trees[oid] = tree
        self.parents[oid] = parents
        return oid

    def _ref(self, ref, tip):
        if self.git:
            self.git.update_ref(self.config[0], ref, tip)

    def _checkout(self, folder):
        if not self.git:
            return
        f = self._folder(folder)
        checkout = self.git.working(folder)
        checkout.sparse = tuple(sorted(set(f.paths + f.extra)))
        tree = self.trees[f.tip]
        for partner in f.partners:
            tree, _ = _merge(self.trees[self.origin], self.trees[partner["tip"]], tree)
        paths = (*checkout.sparse, *(row["zone"] for row in f.partners))
        checkout.files = {name: text.encode() for name, text in tree.items()
                          if any(path == "." or name == path or name.startswith(path + "/") for path in paths)}
        checkout.index = checkout.files.copy()

    def advance_origin(self):
        self.origin = self._commit(self.trees[self.origin])

    def require_version(self, cwd, *, wait=True):
        return supported_version({"version": self.version})

    def initialize(self, repo: Path, base: str, integration: str, zones: dict[str, list[str]], *,
                   remote: str = "origin", checkpoint_remote: str | None = None,
                   root_files: tuple[str, ...] = (), build_dirs: tuple[str, ...] = (),
                   replace: bool = False) -> dict:
        self.require_version(repo)
        config = (repo, base, integration, zones, remote, root_files, build_dirs)
        if self.config == config and self.checkpoint_remote == checkpoint_remote:
            return _ok("init", "already-done")
        if self.git and not self.config:
            tree = self.trees.pop(self.origin)
            self.origin = self.integration = self.git.resolve(repo, base)
            self.trees[self.origin] = tree
        if self.git:
            files = self.git.filesystem
            folder = Path(repo) / ".git/wuji"
            files.ensure_folder(folder)
            path = folder / "config.json"
            held = json.loads(files.read_text(path)) if replace and files.exists(path) else {}
            settings = wuji_config(base, integration, zones, remote, root_files, build_dirs, held)
            if checkpoint_remote is not None:
                settings["checkpoint_remote"] = checkpoint_remote
            files.write_text(path, json.dumps(settings))
        self.checkpoint_remote = checkpoint_remote
        outcome = "replaced" if replace and self.config else "written"
        self.config = deepcopy(config)
        self.paths = deepcopy(zones)
        for zone in zones:
            self.zones.setdefault(zone, self.origin)
            self.bases.setdefault(zone, self.origin)
            self.joined.setdefault(zone, [])
        return _ok("init", outcome)

    def install_guard(self, repo, chain=""):
        if not self.config:
            _refuse("guard", Refusal.NO_CONFIG)
        if self.git:
            files = self.git.filesystem
            hooks = Path(repo) / ".git/hooks"
            files.ensure_folder(hooks)
            guard = "#!/bin/sh\nexec ccwuji guard \"$@\"\n"
            targets = (hooks / "pre-push", hooks / "reference-transaction")
            for hook in targets:
                if files.exists(hook) and files.read_text(hook) != guard:
                    raise WujiRefused({"verb": "guard", "outcome": "refused", "ok": False, "exit": 3, "lines": [str(hook)]})
            for hook in targets:
                files.write_text(hook, guard, mode=0o755)
        self.guard = chain
        return _ok("guard", "installed", chain=chain or None)

    def _partners(self, names):
        partners = []
        for name in names:
            zone, _, request = name.partition("/")
            if zone not in self.zones:
                _refuse("folder", partner=name)
            if request:
                item = next((f for f in self.folders.values() if (f.zone, f.request) == (zone, request)), None)
                if not item:
                    _refuse("folder", partner=name)
                partners.append({"zone": zone, "request": request, "tip": item.tip})
            elif self.zones[zone] != self.origin:
                partners.append({"zone": zone, "tip": self.zones[zone]})
        return partners

    def _folder(self, path):
        if path not in self.folders:
            raise JjError(f"no folder at {path}")
        return self.folders[path]

    def _make(self, zone, folder, paths, request=None, partners=()):
        if not self.config:
            _refuse("folder", Refusal.NO_CONFIG)
        if zone not in self.zones or folder in self.folders:
            _refuse("folder")
        base = self.zones[zone]
        rows = self._partners(partners)
        self.folders[folder] = _Folder(zone, request, list(paths), base, base, rows)
        if self.git:
            self.git.add_worktree(self.config[0], str(folder), f"zone/{zone}",
                                  branch=f"req/{zone}/{request}" if request else None)
            self.git.filesystem.ensure_folder(folder)
            self.git.filesystem.write_text(Path(folder) / ".git", "gitdir: " + self.git.git_dir(folder) + "\n")
            self._checkout(folder)
        return _ok("folder", "made", path=str(folder), kind="request" if request else "zone",
                   zone=zone, request=request, base=base, paths=list(paths), partners=deepcopy(rows))

    def zone_folder(self, repo, zone, folder, *, wait=True):
        self.require_version(repo)
        return self._make(zone, folder, self.paths.get(zone, ()))

    def request_folder(self, repo, zone, name, folder, paths, *, partners=(), wait=True, version_checked=False):
        if not version_checked:
            self.require_version(repo)
        return self._make(zone, folder, paths, name, partners)

    def refresh(self, folder, partners=(), *, wait=True):
        f = self._folder(folder)
        if f.edits:
            raise JjError("local changes are in the way")
        rows = self._partners(partners)
        moved = f.tip != self.zones[f.zone] or rows != f.partners
        tip = self.zones[f.zone]
        answer = _ok("folder", "refreshed" if moved else "already-refreshed", partners=deepcopy(rows), tip=tip)
        if rows:
            tree = self.trees[tip]
            for partner in rows:
                tree, conflicts = _merge(self.trees[self.origin], self.trees[partner["tip"]], tree)
                if conflicts:
                    _refuse("folder", Refusal.CONFLICT, 1, files=conflicts)
            answer["merge"] = self._commit(tree)
        f.base = f.tip = tip
        f.partners = rows
        self._checkout(folder)
        return answer

    def release(self, folder):
        f = self._folder(folder)
        if not f.partners:
            return _ok("folder", "not-on-partners")
        f.partners = []
        self._checkout(folder)
        return _ok("folder", "released", base=f.base, **{"from": f.tip, "to": f.tip})

    def remove(self, repo, folder, *, drop=False, wait=True):
        f = self._folder(folder)
        if f.edits and not drop:
            _refuse("folder")
        if self.git:
            self.git.remove_worktree(repo, str(folder), force=1)
            self.git.filesystem.remove_tree(folder)
        del self.folders[folder]
        return _ok("folder", "removed", path=str(folder), zone=f.zone, request=f.request)

    def widen(self, folder, paths, *, wait=True):
        f = self._folder(folder)
        f.extra.extend(p for p in paths if p not in f.paths and p not in f.extra)
        self._checkout(folder)
        return _ok("folder", "widened", paths=sorted(f.paths + f.extra))

    def narrow(self, folder, *, wait=True):
        f = self._folder(folder)
        f.extra.clear()
        self._checkout(folder)
        return _ok("folder", "narrowed", paths=sorted(f.paths))

    def need(self, folder, paths, *, wait=True):
        f = self._folder(folder)
        self.needs.append((folder, tuple(paths)))
        answered = []
        for path in dict.fromkeys(paths):
            added = path not in f.paths
            if added:
                f.paths.append(path)
            answered.append({"path": path, "added": added})
        self._checkout(folder)
        outcome = "needed" if any(each["added"] for each in answered) else "already-done"
        return _ok("need", outcome, paths=answered)

    def status(self, folder, *, wait=True):
        f = self._folder(folder)
        outcome = "paused" if f.conflicts else "changed" if f.edits else "saved"
        paused = {}
        if f.conflicts and not f.request:
            paused["paused"] = {"files": f.conflicts.copy(), "commit": f.tip, "onto": self.origin}
        return _ok("status", outcome, **paused, zone=f.zone, request=f.request, partners=deepcopy(f.partners),
                   zone_moved=not wuji_holds(self.parents, f.tip, self.zones[f.zone]),
                   joined=f.request in self.joined[f.zone], saved=not f.edits, changed=sorted(f.edits), base=f.base,
                   paused_files=f.conflicts.copy(), paused_commit=f.tip if f.conflicts else None)

    def write(self, folder, path, text):
        f = self._folder(folder)
        if self.trees[f.tip].get(path) == text:
            f.edits.pop(path, None)
        else:
            f.edits[path] = text

    def rename(self, folder, old, new, text):
        """Record the rename explicitly so the fake does not have to guess Git's similarity score."""
        f = self._folder(folder)
        f.edits[old] = None
        f.edits[new] = text
        self.renames.setdefault(f.zone, {})[old] = new

    def _onto_origin(self, zone, source):
        tree, conflicts = _merge(self.trees[self.bases[zone]], self.trees[source], self.trees[self.origin])
        for old, new in self.renames.get(zone, {}).items():
            if old not in self.trees[self.origin] and new not in self.trees[self.origin] and new in tree:
                conflicts.append(new)
        return tree, conflicts

    def _save(self, f, paths, message):
        tree = self.trees[f.tip].copy()
        saved = []
        for path in paths:
            if path in f.edits:
                saved.append({"path": path, "change": "modified" if path in tree else "added"})
                value = f.edits.pop(path)
                if value is None:
                    tree.pop(path, None)
                    saved[-1]["change"] = "deleted"
                else:
                    tree[path] = value
        if saved:
            if f.request:
                self.subjects[f.zone, f.request] = message.splitlines()[0]
                message += f"\n\nWuji-Request: {f.request}"
            f.tip = self._commit(tree, (f.tip,), message)
            branch = f"req/{f.zone}/{f.request}" if f.request else f"zone/{f.zone}"
            self._ref("refs/heads/" + branch, f.tip)
        return saved

    def save(self, folder, paths, sentence):
        f = self._folder(folder)
        saved = self._save(f, paths or tuple(f.edits), sentence)
        return _ok("save", "saved" if saved else "unchanged", saved=saved, commit=f.tip, written=bool(saved))

    def save_push(self, folder: Path, paths: tuple[str, ...] = (), sentence: str | None = None, *,
                  timeout: float = 600) -> dict:
        return self.checkpoint.save_push(folder, paths, sentence)

    def commit_files(self, folder, paths, message, *, wait=True):
        f = self._folder(folder)
        if f.request or not self._save(f, paths, message):
            _refuse("commit-files")
        self.zones[f.zone] = f.tip
        return _ok("commit-files", "committed", commit=f.tip, paths=list(paths))

    def join(self, folder, partners=(), *, wait=True):
        f = self._folder(folder)
        name = f"join-{f.zone}"
        if wait and name in self.held:
            self.clock.advance_until(None, lambda: name not in self.held)
        if name in self.held:
            lock = Path(self.config[0]) / ".git/wuji/locks" / f"{name}.lock"
            raise WujiRefused({
                "verb": "join", "ok": False, "exit": 4, "outcome": Refusal.BUSY.value,
                "lines": [f"the lock {lock} is held by pid 1 on fake for op test since "
                          f"{int(self.clock.now())} (unix seconds); nothing ran"],
            })
        self._check_paused("join", f.zone)
        self._save(f, tuple(f.edits), "save")
        target = self.zones[f.zone]
        rows = self._partners(partners or tuple(row["zone"] for row in f.partners))
        if target != f.base or rows != f.partners:
            tree, f.conflicts = _merge(self.trees[f.base], self.trees[f.tip], self.trees[target])
            for row in rows:
                _, conflicts = _merge(self.trees[self.origin], tree, self.trees[row["tip"]])
                f.conflicts.extend(conflicts)
            if f.conflicts:
                _refuse("join", Refusal.CONFLICTED, 1, commit=f.tip, files=f.conflicts.copy())
            f.base, f.partners, f.tip = target, rows, self._commit(tree, (target,), f"rebased\n\nWuji-Request: {f.request}")
            return _ok("join", "rebased", to=f.tip)
        self.request_trees.setdefault(f.zone, []).append((f.request, self.trees[f.base], self.trees[f.tip]))
        self.zones[f.zone] = f.tip
        self._ref(f"refs/heads/zone/{f.zone}", f.tip)
        self.joined[f.zone].append(f.request)
        f.partners = []
        self._checkout(folder)
        return _ok("join", "joined", to=f.tip, saved_commit=f.tip)

    def resolve(self, folder, *, zone=False):
        f = self._folder(folder)
        if not f.conflicts or zone != (f.request is None):
            _refuse("resolve")
        if self.git:
            files = self.git.filesystem
        if not f.marked:
            f.marked = True
            f.edits.update(dict.fromkeys(f.conflicts, "<<<<<<<"))
            if self.git:
                for path in f.conflicts:
                    target = Path(folder) / path
                    files.ensure_folder(target.parent)
                    files.write_text(target, "<<<<<<<")
            _refuse("resolve", Refusal.FILES_WRITTEN, 1, files=f.conflicts.copy(), commit=f.tip)
        if self.git:
            for path in f.conflicts:
                target = Path(folder) / path
                if f.edits.get(path) == "<<<<<<<":
                    f.edits[path] = files.read_text(target) if files.exists(target) else None
        if any("<<<<<<<" in (text or "") for text in f.edits.values()):
            _refuse("resolve", Refusal.STILL_MARKED, 1)
        target = self.origin if zone else self.zones[f.zone]
        base = self.bases[f.zone] if zone else f.base
        tree, _ = _merge(self.trees[base], self.trees[f.tip], self.trees[target])
        resolved = {p: text for p, text in (tree | f.edits).items() if text is not None}
        f.tip = self._commit(resolved, (target,))
        branch = f"zone/{f.zone}" if zone else f"req/{f.zone}/{f.request}"
        self._ref("refs/heads/" + branch, f.tip)
        f.base, f.conflicts, f.marked = target, [], False
        f.edits.clear()
        if zone:
            self.zones[f.zone], self.bases[f.zone] = f.tip, target
            self.renames.pop(f.zone, None)
        return _ok("resolve", "moved" if zone else "rebased", to=f.tip)

    def _check_paused(self, verb, zone):
        for path, f in self.folders.items():
            if f.zone == zone and not f.request and f.conflicts:
                _refuse(verb, Refusal.ZONE_PAUSED, paused_folder=str(path))

    def _replay(self, zone, tip, without=()):
        for name, before, after in self.request_trees.get(zone, ()):
            if name in without:
                continue
            replay, conflicts = _merge(before, after, self.trees[tip])
            if conflicts:
                _refuse("squash", Refusal.CONFLICT, 1, files=conflicts)
            tip = self._commit(replay, (tip,), f"{self.subjects[zone, name]}\n\nWuji-Request: {name}")
        return tip

    def squash(self, repo, zone, message=None, *, fix=None, without=(), wait=True):
        if not self.config:
            _refuse("squash", Refusal.NO_CONFIG)
        if zone not in self.zones or (fix and fix not in self.joined[zone]):
            _refuse("squash")
        self._check_paused("squash", zone)
        source = self.zones[zone]
        if without:
            if not set(without) <= set(self.joined[zone]):
                _refuse("squash")
            source = self._replay(zone, self.bases[zone], without)
        tree, conflicts = self._onto_origin(zone, source)
        if conflicts:
            _refuse("squash", Refusal.CONFLICT, 1, files=conflicts)
        if tree == self.trees[self.origin]:
            return _ok("squash", Refusal.NOTHING_TO_SQUASH.value, source=source)
        seed = sha1(repr((source, zone)).encode()).hexdigest()
        change = "".join(chr(ord("k") + int(d, 16)) for d in seed[:32])
        change = self.squashes.get(zone, {}).get("change_id", change)
        requests = [r for r in self.joined[zone] if r not in without]
        subject = message or f"{zone}: {len(requests)} requests"
        lines = "\n".join(f"- {r}: {self.subjects[zone, r]}" for r in requests)
        body = f"{subject}\n\n{lines}\n\nWuji-Change-Id: {change}\nWuji-Squash-Of: {source}"
        tip = self._commit(tree, (self.origin,), body)
        self._ref(f"refs/wuji/squash/{zone}", tip)
        self.squash_bases[tip] = self.origin
        self.squashes[zone] = {"change_id": change, "commit": tip, "source": source}
        return _ok("squash", "squashed", **self.squashes[zone], requests=requests)

    def withdraw(self, repo, zone):
        if zone not in self.squashes:
            _refuse("withdraw")
        old = self.squashes.pop(zone)
        self._ref(f"refs/wuji/squash/{zone}", None)
        return _ok("withdraw", "withdrawn", withdrawn=old["commit"], change_id=old["change_id"])

    def rereview(self, repo, approved, commit, *, wait=True):
        if approved not in self.trees or commit not in self.trees:
            _refuse("rereview")
        def patch(tip):
            tree = self.trees[tip]
            base = self.trees[self.squash_bases.get(tip, self.origin)]
            return {p: (base.get(p), tree.get(p)) for p in base.keys() | tree.keys() if tree.get(p) != base.get(p)}

        old, new = patch(approved), patch(commit)
        changed = sorted(p for p in old.keys() | new.keys() if old.get(p) != new.get(p))
        return _ok("rereview", "changed" if changed else "same-patch", same_patch=not changed) | {"lines": changed}

    def _trial(self, verb, commits):
        tree = self.trees[self.integration]
        for name in commits:
            tip = next((s["commit"] for s in self.squashes.values() if s["change_id"] == name), name)
            if tip not in self.trees:
                _refuse(verb)
            base = self.squash_bases.get(tip, self.origin)
            tree, conflicts = _merge(self.trees[base], self.trees[tip], tree)
            if conflicts:
                _refuse(verb, Refusal.CONFLICT, 1, files=conflicts)
        return tree

    def would_merge(self, repo, squash, partners=()):
        self._trial("would-merge", (squash, *partners))
        return _ok("would-merge", "merges", commit=squash)

    def add_evidence(self, repo, name, commit):
        if commit not in self.trees:
            _refuse("evidence")
        self.evidence.setdefault(commit, set()).add(name)
        return _ok("evidence", "recorded", record={"commit": commit, "name": name, "actor": OLD_STORED.made_by})

    def list_evidence(self, repo: Path, commit: str) -> frozenset[str]:
        if commit not in self.trees:
            _refuse("evidence")
        return frozenset(self.evidence.get(commit, ()))

    def _require(self, verb, tip, names):
        if not self.evidence.get(tip, set()).intersection(names):
            _refuse(verb, Refusal.EVIDENCE_MISSING, missing=["|".join(names)], commit=tip)

    def land(self, repo, commit):
        self._require("land", commit, ("approval",))
        tree = self._trial("land", (commit,))
        if self.landing_base is None:
            self.landing_base = self.origin
        self.integration = commit if tree == self.trees[commit] else self._commit(tree, (self.integration, commit))
        self._ref("refs/heads/" + self.config[2], self.integration)
        return _ok("land", "landed", integration=self.integration, settled=[])

    def back_out(self, repo):
        self.integration, self.landing_base = self.origin, None
        self._ref("refs/heads/" + self.config[2], self.integration)
        return _ok("back-out", "backed-out", integration=self.integration)

    def _checked_out(self, repo, ref):
        if self.git:
            return [w.path for w in self.git.worktrees(repo) if w.branch == ref]
        return [str(repo)] if self.checked_out else []

    def publish(self, repo, *, push=True):
        _, base, _, _, remote, *_ = self.config
        ref = "refs/heads/" + base
        paths = self._checked_out(repo, ref)
        if paths:
            _refuse("publish", Refusal.CHECKED_OUT, pushed=False, branch=base, checked_out=paths,
                    lines=[f"{base} is checked out at {' and '.join(paths)}, so moving it would leave "
                           "that checkout's files behind the branch; nothing was pushed or moved"])
        if push and self.git:
            head = self.git.remote_refs(repo, remote).get(ref)
            if head and head != self.landing_base:
                self.git.fetch_branch(repo, base)
                self.origin = head
                self._ref(ref, head)
                self.trees[head] = {p: self.git.blob(repo, f"{head}:{p}").decode()
                                    for p in self.git.tree_names(repo, head)}
        if self.landing_base != self.origin:
            self.back_out(repo)
            _refuse("publish", Refusal.ORIGIN_MOVED, found=self.origin, integration=self.origin, pushed=False)
        self._require("publish", self.integration, PUBLISH_EVIDENCE)
        self.origin, self.landing_base = self.integration, None
        self._ref(ref, self.origin)
        if push:
            if self.git:
                self.git.push_ref(repo, remote, ref, self.origin)
            self.pushed = self.origin
        return _ok("publish", "published", origin=self.origin, pushed=push)

    def protect(self, branch: str) -> None:
        wuji_push_protected(self, branch, self.origin)

    def promote(self, repo: Path, branch: str, commit: str) -> dict:
        if branch not in self.protected or commit not in self.trees:
            _refuse("promote")
        tip = self.protected[branch]
        pushed = wuji_can_promote(self.parents, branch, tip, commit)
        if pushed:
            wuji_push_protected(self, branch, commit)
        return _ok("promote", "promoted" if pushed else "held", branch=branch, to=commit, pushed=pushed) | {"from": tip}

    def after_publish(self, repo, published, movers):
        if "land" in self.held:
            _refuse("after-publish", Refusal.BUSY, 4)
        wuji_check_movers(movers, self.squashes, self.parents, self.origin)
        if self.git:
            files = self.git.filesystem
            for path, f in self.folders.items():
                if f.request and files.is_dir(path) and not files.exists(Path(path) / ".git"):
                    raise WujiRefused({"verb": "after-publish", "ok": False, "exit": 5, "outcome": "failed",
                                           "lines": [f"git could not find the git dir of {path}"]})
        moved, current, paused, conflicted, lines = [], [], [], [], []
        for zone in ([published] if published else []) + list(movers):
            if self.bases[zone] == self.origin:
                current.append(zone)
                continue
            tree, conflicts = self._onto_origin(zone, self.zones[zone])
            if zone == published:
                self.squashes.pop(zone, None)
                self._ref(f"refs/wuji/squash/{zone}", None)
                self.joined[zone].clear()
                self.request_trees.pop(zone, None)
                self.renames.pop(zone, None)
                tree, conflicts = self.trees[self.origin], []
            if conflicts:
                tip = self.zones[zone]
                conflicted.append(zone)
                for folder, f in self.folders.items():
                    if f.zone == zone and not f.request and f.tip == tip:
                        f.conflicts = conflicts
                        paused.append({"zone": zone, "folder": str(folder), "commit": tip})
                        lines.append(f"zone {zone} left in place: its replay onto origin conflicted at {tip}; "
                                     f"paused in {folder}")
                        break
                else:
                    lines.append(f"zone {zone} left in place at {tip}: replaying {tip} onto origin conflicts in:")
                lines.extend(conflicts)
                continue
            tip = self.origin
            if tree != self.trees[self.origin]:
                tip = self._replay(zone, tip)
                if self.trees[tip] != tree:
                    tip = self._commit(tree, (tip,))
            self.zones[zone] = tip
            self._ref(f"refs/heads/zone/{zone}", tip)
            self.bases[zone] = self.origin
            for f in self.folders.values():
                if f.zone == zone and not f.request and not f.partners:
                    f.base = f.tip = self.zones[zone]
            moved.append(zone)
        return _ok("after-publish", "after-published", moved=moved, current=current,
                   held=[], paused=paused, conflicted=conflicted) | {"lines": lines}
