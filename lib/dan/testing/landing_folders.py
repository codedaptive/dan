"""Folder tests share one in-memory file store, command table and timeline per case."""
import sys
from contextlib import nullcontext
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from dan.fakes.ccjin import Check, FakeJin
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.git import FakeGit
from dan.fakes.proc import FakeProc
from dan.fakes.team import RequestTeam
from dan.fakes.wuji import FakeWuji
from dan.integration.rit_roots import rit_roots
from dan.model.process import Result
from dan.program.zone_rules import ZoneRules
from dan.zone.plan_legs import plan_legs
from dan.zone.root_plan import root_plan
from dan.zone.scope_dirs import scope_dirs


def refuse(message, code=5):
    print(message, file=sys.stderr)
    raise SystemExit(code)


def folder_case(*roots, **services):
    clock = FakeClock(100)
    files = FakeFiles(*roots, clock=clock)
    return SimpleNamespace(emit=print, stderr=lambda: sys.stderr, environment=dict, child_env=dict, clock=clock, files=files, proc=FakeProc(clock, files=files),
                           git_history=FakeGit(clock, files=files), history=SimpleNamespace(wuji=FakeWuji(clock)), env={}, die=refuse,
                           GATE=3, CONFLICT=2, **{"pid": 1, **services})


def request_case():
    ports = folder_case(here=Path("/bin"), find_tool=lambda name: (name, []), output=print)
    team = RequestTeam(ports)
    team.lab = False
    team.m = {"land": {"enabled": True, "jin": 2}, "env": {"TMPDIR": "/tmp", "GROUP": "old", "CODETEAM_TEST_GROUP": "old"}}
    ports.jin = FakeJin(ports.clock, {"suite": Check(("src",), lambda inputs: inputs.get("src") == "ok")})
    ports.jin.files["src"] = "ok"
    return ports, team


def bind_zone_tool(ports):
    zone_ports = SimpleNamespace(files=ports.files, rules=ZoneRules(ports.files), env={})
    ports.zone_ports = lambda: zone_ports
    ports.zone_tool = lambda: SimpleNamespace(scope_dirs=partial(scope_dirs, ports=zone_ports),
                                              plan_legs=partial(plan_legs, ports=zone_ports),
                                              root_plan=partial(root_plan, ports=zone_ports))
    return ports


RIT_SELECTOR = "rit_"


def bind_rit_roots(ports):
    ports.rit_roots = partial(rit_roots, files=ports.files)
    return ports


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
