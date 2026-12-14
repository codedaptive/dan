"""An in-memory Wuji repository. Trees are immutable snapshots, folder edits are private until saved."""
from copy import deepcopy
from dataclasses import dataclass, field
from hashlib import sha1

from dan.fakes.clock import FakeClock
from dan.model.errors import JjError, WujiRefused
from dan.model.history import Refusal
from dan.model.wuji import MIN_VERSION, PUBLISH_EVIDENCE, supported_version


def _ok(verb, outcome, **fields):
    return dict(verb=verb, ok=True, exit=0, outcome=outcome, lines=[], **fields)


def _refuse(verb, reason=Refusal.REFUSED, code=3, **fields):
    raise WujiRefused(dict(verb=verb, ok=False, exit=code, outcome=reason.value, lines=[reason.value], **fields))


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


_DEFAULT_VERSION = ".".join(map(str, MIN_VERSION))


class FakeWuji:
    """One instance represents one repository, including its linked folders."""

    def __init__(self, clock: FakeClock, files=None, *, version=_DEFAULT_VERSION):
        self.clock = clock
        self.version = version
        self.trees = {}
        self.origin = self.integration = self._commit(dict(files or {}))
        self.config = None
        self.paths = {}
        self.zones = {}
        self.joined = {}
        self.bases = {}
        self.guard = None
        self.held = set()
        self.folders = {}
        self.squashes = {}
        self.evidence = {}
        self.landing_base = None
        self.pushed = None

    def _commit(self, tree):
        oid = sha1(repr((self.clock.now_ns(), len(self.trees), sorted(tree.items()))).encode()).hexdigest()
        self.trees[oid] = tree
        return oid

    def advance_origin(self):
        self.origin = self._commit(self.trees[self.origin])

    def require_version(self, cwd, *, wait=True):
        return supported_version({"version": self.version})

    def initialize(self, repo, base, integration, zones, *, remote="origin", root_files=(), build_dirs=()):
        self.require_version(repo)
        config = (repo, base, integration, zones, remote, root_files, build_dirs)
        if self.config == config:
            return _ok("init", "already-done")
        self.config = deepcopy(config)
        self.paths = deepcopy(zones)
        for zone in zones:
            self.zones.setdefault(zone, self.origin)
            self.bases.setdefault(zone, self.origin)
            self.joined.setdefault(zone, [])
        return _ok("init", "written")

    def install_guard(self, repo, chain=""):
        if not self.config:
            _refuse("guard", Refusal.NO_CONFIG)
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
        return _ok("folder", "made", path=str(folder), kind="request" if request else "zone",
                   zone=zone, request=request, base=base, paths=list(paths), partners=deepcopy(rows))

    def zone_folder(self, repo, zone, folder, *, wait=True):
        self.require_version(repo)
        return self._make(zone, folder, self.paths.get(zone, ()))

    def request_folder(self, repo, zone, name, folder, paths, *, partners=(), wait=True):
        self.require_version(repo)
        return self._make(zone, folder, paths, name, partners)

    def refresh(self, folder, partners=(), *, wait=True):
        f = self._folder(folder)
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
        return answer

    def release(self, folder):
        f = self._folder(folder)
        if not f.partners:
            return _ok("folder", "not-on-partners")
        f.partners = []
        return _ok("folder", "released", base=f.base)

    def remove(self, repo, folder, *, drop=False, wait=True):
        f = self._folder(folder)
        if f.edits and not drop:
            _refuse("folder")
        del self.folders[folder]
        return _ok("folder", "removed", path=str(folder), zone=f.zone, request=f.request)

    def widen(self, folder, paths, *, wait=True):
        f = self._folder(folder)
        f.extra.extend(p for p in paths if p not in f.paths and p not in f.extra)
        return _ok("folder", "widened", paths=sorted(f.paths + f.extra))

    def narrow(self, folder, *, wait=True):
        f = self._folder(folder)
        f.extra.clear()
        return _ok("folder", "narrowed", paths=sorted(f.paths))

    def need(self, folder, path, *, wait=True):
        f = self._folder(folder)
        added = path not in f.paths
        if added:
            f.paths.append(path)
        return _ok("need", "needed" if added else "already-done", paths=[{"path": path, "added": added}])

    def status(self, folder, *, wait=True):
        f = self._folder(folder)
        outcome = "paused" if f.conflicts else "changed" if f.edits else "saved"
        paused = {}
        if f.conflicts and not f.request:
            paused["paused"] = {"files": f.conflicts.copy(), "commit": f.tip, "onto": self.origin}
        return _ok("status", outcome, **paused, zone=f.zone, request=f.request, partners=deepcopy(f.partners),
                   zone_moved=f.base != self.zones[f.zone], joined=f.request in self.joined[f.zone],
                   saved=not f.edits, changed=sorted(f.edits), base=f.base,
                   paused_files=f.conflicts.copy(), paused_commit=f.tip if f.conflicts else None)

    def write(self, folder, path, text):
        f = self._folder(folder)
        if self.trees[f.tip].get(path) == text:
            f.edits.pop(path, None)
        else:
            f.edits[path] = text

    def _save(self, f, paths):
        tree = self.trees[f.tip].copy()
        saved = []
        for path in paths:
            if path in f.edits:
                saved.append({"path": path, "change": "modified" if path in tree else "added"})
                tree[path] = f.edits.pop(path)
        if saved:
            f.tip = self._commit(tree)
        return saved

    def save(self, folder, paths, sentence):
        f = self._folder(folder)
        saved = self._save(f, paths or tuple(f.edits))
        return _ok("save", "saved" if saved else "unchanged", saved=saved, commit=f.tip, written=bool(saved))

    def commit_files(self, folder, paths, message, *, wait=True):
        f = self._folder(folder)
        if f.request or not self._save(f, paths):
            _refuse("commit-files")
        self.zones[f.zone] = f.tip
        return _ok("commit-files", "committed", commit=f.tip, paths=list(paths))

    def join(self, folder, partners=()):
        f = self._folder(folder)
        self._check_paused("join", f.zone)
        self._save(f, tuple(f.edits))
        target = self.zones[f.zone]
        rows = self._partners(partners)
        if target != f.base or rows != f.partners:
            tree, f.conflicts = _merge(self.trees[f.base], self.trees[f.tip], self.trees[target])
            if f.conflicts:
                _refuse("join", Refusal.CONFLICTED, 1, commit=f.tip, files=f.conflicts.copy())
            f.base, f.partners, f.tip = target, rows, self._commit(tree)
            return _ok("join", "rebased", to=f.tip)
        self.zones[f.zone] = f.tip
        self.joined[f.zone].append(f.request)
        return _ok("join", "joined", to=f.tip, saved_commit=f.tip)

    def resolve(self, folder, *, zone=False):
        f = self._folder(folder)
        if not f.conflicts or zone != (f.request is None):
            _refuse("resolve")
        if not f.marked:
            f.marked = True
            f.edits.update(dict.fromkeys(f.conflicts, "<<<<<<<"))
            _refuse("resolve", Refusal.FILES_WRITTEN, 1, files=f.conflicts.copy(), commit=f.tip)
        if any("<<<<<<<" in text for text in f.edits.values()):
            _refuse("resolve", Refusal.STILL_MARKED, 1)
        target = self.origin if zone else self.zones[f.zone]
        tree, _ = _merge(self.trees[f.base], self.trees[f.tip], self.trees[target])
        f.tip = self._commit(tree | f.edits)
        f.base, f.conflicts, f.marked = target, [], False
        f.edits.clear()
        if zone:
            self.zones[f.zone], self.bases[f.zone] = f.tip, target
        return _ok("resolve", "moved" if zone else "rebased", to=f.tip)

    def _check_paused(self, verb, zone):
        for path, f in self.folders.items():
            if f.zone == zone and not f.request and f.conflicts:
                _refuse(verb, Refusal.ZONE_PAUSED, paused_folder=str(path))

    def squash(self, repo, zone, message=None, *, fix=None, wait=True):
        if not self.config:
            _refuse("squash", Refusal.NO_CONFIG)
        if zone not in self.zones or (fix and fix not in self.joined[zone]):
            _refuse("squash")
        self._check_paused("squash", zone)
        source = self.zones[zone]
        tree, conflicts = _merge(self.trees[self.bases[zone]], self.trees[source], self.trees[self.origin])
        if conflicts:
            _refuse("squash", Refusal.CONFLICT, 1, files=conflicts)
        if tree == self.trees[self.origin]:
            return _ok("squash", Refusal.NOTHING_TO_SQUASH.value, source=source)
        tip = self._commit(tree)
        change = "".join(chr(ord("k") + int(d, 16)) for d in tip[:32])
        change = self.squashes.get(zone, {}).get("change_id", change)
        self.squashes[zone] = {"change_id": change, "commit": tip, "source": source}
        return _ok("squash", "squashed", **self.squashes[zone], requests=self.joined[zone].copy())

    def withdraw(self, repo, zone):
        if zone not in self.squashes:
            _refuse("withdraw")
        old = self.squashes.pop(zone)
        return _ok("withdraw", "withdrawn", withdrawn=old["commit"], change_id=old["change_id"])

    def rereview(self, repo, approved, commit, *, wait=True):
        if approved not in self.trees or commit not in self.trees:
            _refuse("rereview")
        same = self.trees[approved] == self.trees[commit]
        return _ok("rereview", "same-patch" if same else "changed", same_patch=same)

    def _trial(self, verb, commits):
        tree = self.trees[self.integration]
        for name in commits:
            tip = next((s["commit"] for s in self.squashes.values() if s["change_id"] == name), name)
            if tip not in self.trees:
                _refuse(verb)
            tree, conflicts = _merge(self.trees[self.origin], self.trees[tip], tree)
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
        return _ok("evidence", "recorded", record={"commit": commit, "name": name, "actor": "codeteam-land"})

    def _require(self, verb, tip, names):
        if not self.evidence.get(tip, set()).intersection(names):
            _refuse(verb, Refusal.EVIDENCE_MISSING, missing=["|".join(names)], commit=tip)

    def land(self, repo, commit):
        self._require("land", commit, ("approval",))
        tree = self._trial("land", (commit,))
        if self.landing_base is None:
            self.landing_base = self.origin
        self.integration = commit if tree == self.trees[commit] else self._commit(tree)
        return _ok("land", "landed", integration=self.integration, settled=[])

    def back_out(self, repo):
        self.integration, self.landing_base = self.origin, None
        return _ok("back-out", "backed-out", integration=self.integration)

    def publish(self, repo, *, push=True):
        if self.landing_base != self.origin:
            self.back_out(repo)
            _refuse("publish", Refusal.ORIGIN_MOVED, found=self.origin, integration=self.origin, pushed=False)
        self._require("publish", self.integration, PUBLISH_EVIDENCE)
        self.origin, self.landing_base = self.integration, None
        if push:
            self.pushed = self.origin
        return _ok("publish", "published", origin=self.origin, pushed=push)

    def after_publish(self, repo, published, movers):
        if "land" in self.held:
            _refuse("after-publish", Refusal.BUSY, 4)
        moved, current, paused, conflicted, lines = [], [], [], [], []
        for zone in ([published] if published else []) + list(movers):
            if self.bases[zone] == self.origin:
                current.append(zone)
                continue
            tree, conflicts = _merge(self.trees[self.bases[zone]], self.trees[self.zones[zone]], self.trees[self.origin])
            if zone == published:
                self.squashes.pop(zone, None)
                self.joined[zone].clear()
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
            self.zones[zone] = self.origin if tree == self.trees[self.origin] else self._commit(tree)
            self.bases[zone] = self.origin
            for f in self.folders.values():
                if f.zone == zone and not f.request and not f.partners:
                    f.base = f.tip = self.zones[zone]
            moved.append(zone)
        return _ok("after-publish", "after-published", moved=moved, current=current,
                   held=[], paused=paused, conflicted=conflicted) | {"lines": lines}
