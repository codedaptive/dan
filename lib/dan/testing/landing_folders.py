"""Folder tests share one in-memory file store, command table and timeline per case."""
import sys
from collections import namedtuple
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from dan.fakes.ccjin import Check, FakeJin
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.git import FakeGit
from dan.fakes.proc import FakeProc
from dan.fakes.promotion import FakePolicy
from dan.fakes.team import RequestTeam
from dan.fakes.wuji import FakeWuji
from dan.model.policy_fault import PolicyFault
from dan.model.process import Result

try:
    from dan.model.lifecycle_fact import LifecycleFact
except ModuleNotFoundError as error:
    if error.name != "dan.model.lifecycle_fact":
        raise

    _FACTS = {kind: namedtuple("LifecycleFact", ("kind", *fields), defaults=(None,))
              for kind, fields in (("join", ("revision", "set")), ("zone-test-pass", ("revision", "outcome")),
                                   ("push-verified", ("pushed", "remote")))}

    def LifecycleFact(*, kind, **values):
        return _FACTS[kind](kind, **values)


class FakeLifecycle:
    def __init__(self):
        self.history, self.attribution, self._orders = {}, {}, set()

    @staticmethod
    def key(store, order):
        return None if store is None else str(store), order

    def register(self, store, *orders):
        self._orders.update(self.key(store, order) for order in orders)

    def lifecycle_facts(self, order, *, store):
        key = self.key(store, order)
        if key not in self._orders:
            raise PolicyFault("absent")
        return tuple(self.history.get(key, ()))

    def report_join(self, order, *, store, at, actor, revision, set=None):
        return self._report(order, store, at, actor, "join", revision=revision, set=set)

    def report_zone_test(self, order, *, store, at, actor, revision):
        return self._report(order, store, at, actor, "zone-test-pass", revision=revision, outcome="passed")

    def report_push_verified(self, order, *, store, at, actor, pushed, remote):
        return self._report(order, store, at, actor, "push-verified", pushed=pushed, remote=remote)

    def _report(self, order, store, at, actor, kind, **values):
        if not at or not actor:
            raise PolicyFault("evidence-missing")
        key = self.key(store, order)
        if key not in self._orders:
            raise PolicyFault("no-fixture")
        if kind == "join" and any(fact.kind == "join" and fact.revision != values["revision"]
                                  for fact in self.history.get(key, ())):
            raise PolicyFault("already-joined")
        self.history.setdefault(key, []).append(LifecycleFact(kind=kind, **values))
        self.attribution.setdefault(key, []).append((kind, at, actor))
        return {"id": order}


def refuse(message, code=5):
    print(message, file=sys.stderr)
    raise SystemExit(code)


def folder_case(*roots, **services):
    clock = FakeClock(100)
    files = FakeFiles(*roots, clock=clock)
    git = FakeGit(clock, files=files)
    return SimpleNamespace(emit=print, stderr=lambda: sys.stderr, environment=dict, child_env=dict, clock=clock, files=files, proc=FakeProc(clock, files=files),
                           history=SimpleNamespace(wuji=FakeWuji(clock)), env={}, die=refuse, GATE=3, CONFLICT=2,
                           **{"git_history": git, "git_index": git, "pid": 1, "promotion": FakePolicy([]), **services})


def request_case():
    ports = folder_case(here=Path("/bin"), find_tool=lambda name: (name, []), output=print)
    team = RequestTeam(ports)
    team.lab = False
    team.m = {"land": {"enabled": True, "jin": 2}, "env": {"TMPDIR": "/tmp", "GROUP": "old", "CODETEAM_TEST_GROUP": "old"}}
    ports.jin = FakeJin(ports.clock, {"suite": Check(("src",), lambda inputs: inputs.get("src") == "ok")})
    ports.jin.files["src"] = "ok"
    return ports, team


RIT_SELECTOR = "rit_"


def set_rit_selector(team, selector):
    team.m["land"]["rit_selector"] = selector


def disposal_case():
    ports = folder_case()
    team = RequestTeam(ports)
    tree = team.root / "wo/app/work"
    ports.files.ensure_folder(tree)
    ports.files.write_text(tree / ".git", "worktree")
    ports.files.ensure_folder(team.dir / "queue")
    ports.here = Path("/tool/bin")
    ports.files.ensure_folder("/tool/zone")
    ports.files.write_text("/tool/zone/zone.mk", "zone-clean:\n")
    ports.zone_tool = lambda: SimpleNamespace(review_findings=lambda _: [])
    ports.find_tool = lambda _: (None, [])
    events = []

    def git(inv):
        args = inv.argv
        if args[1:4] == ("worktree", "remove", str(tree)):
            events.append(("remove", str(tree)))
            ports.files.remove_tree(tree)
        if args[1:3] == ("worktree", "list"):
            return 0, Result(0, f"worktree {tree}\nbranch refs/heads/req/app/work\n".encode())
        if "--show-toplevel" in args:
            return 0, Result(0, str(tree).encode())
        if "--path-format=absolute" in args:
            return 0, Result(0, b"/gitdir")
        if args[1:2] == ("rev-parse",):
            return 0, Result(0, b"tip")
        return 0, Result(0)

    ports.proc.programs["git"] = git
    ports.history.zit_lock = lambda *args: nullcontext()
    ports.history.squash_out = lambda *args: None
    ports.history.join = lambda *args, **kwargs: SimpleNamespace(status="joined", conflicts={}, warning=None)
    ports.history.fold_fix = lambda *args, **kwargs: (SimpleNamespace(change_id="change", commit_id="new"), None)

    def remove_folder(repo, workspace):
        events.append(("remove", str(tree)))
        ports.files.remove_tree(tree)

    ports.history.remove_folder = Mock(side_effect=remove_folder)
    team.zones = {"app": ["app"]}
    return ports, team, tree, events
