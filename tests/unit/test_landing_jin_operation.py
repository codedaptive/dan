import json
import sys
from functools import partial
from contextlib import contextmanager, nullcontext
from datetime import datetime
from itertools import count
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from dan.fakes.git import FakeGit
from dan.fakes.team import RequestTeam
from dan.integration.itest_lock import itest_lock
from dan.integration.recheck_at import recheck_at
from dan.integration.lane_hold_moved import lane_hold_moved
from dan.integration.lane_hold_moved_owed import lane_hold_moved_owed
from dan.landing.approval import fold
from dan.landing.checks import base_red_filter, proof
from dan.landing.checks.tool_fault import ToolFault
from dan.landing.main.cli import main
from dan.landing.recheck.advance import advance_queue
from dan.landing.recheck.runner import run_recheck_tick
from dan.landing.validation.runner import run_validation_tick
from dan.model.history import JoinResult
from dan.model.jin_index_unavailable import JinIndexUnavailable
from dan.model.jin_queue_unavailable import JinQueueUnavailable
from dan.model.process import Result
from dan.program import landing, landing_commands
from dan.testing.landing_folders import folder_case
from dan.testing.landing_queue import queue_ports
from dan.testing.validation import validation_inputs


@pytest.mark.parametrize("inner_refuses", [False, True], ids=["inner-pass", "inner-refusal"])
def test_jin_operation_nested_refusal(monkeypatch, tmp_path, inner_refuses):
    root = tmp_path / "request"
    other = tmp_path / "other"
    seen = []

    class RefusingJin:
        def __init__(self, proc, binary, *, slot, sync):
            self.operation_id = sync.operation_id

        def prove(self, folder, *, level, base=None, env=None):
            seen.append((self, folder, level, base))
            if folder == root and (self.operation_id in ("outer", "request-refusal") or
                                   self.operation_id == "inner" and inner_refuses):
                raise JinIndexUnavailable("index unavailable")
            return {"exit": 0, "tests": [], "findings": [], "refusal": None}

    module = ModuleType("dan.adapters.ting_sync")
    module.TingSync = lambda proc, *, operation_id: SimpleNamespace(operation_id=operation_id)
    monkeypatch.setitem(sys.modules, "dan.adapters.ting_sync", module)
    monkeypatch.setattr(landing, "Ccjin", RefusingJin)
    ports = landing.landing_ports(tmp_path / "bin")
    monkeypatch.setattr(ports.clock, "new_sid", lambda: "request-refusal")
    previous = object()
    ports.jin = previous
    team = SimpleNamespace(m={"land": {"jin": 2}, "env": {"TMPDIR": str(tmp_path)}},
                           root=tmp_path, manifest=tmp_path / "team.toml")
    rec = {"tree": str(root), "wo": "request"}

    with ports.jin_operation("outer"):
        outer = ports.jin
        with pytest.raises(JinIndexUnavailable, match="index unavailable"):
            proof.gate(ports, team, root, level="zut", base="zone-tip")
        assert proof.gate(ports, team, other, level="zut", base="zone-tip")["exit"] == 0
        with ports.jin_operation("inner"):
            inner = ports.jin
            assert inner is not outer
            if inner_refuses:
                with pytest.raises(JinIndexUnavailable, match="index unavailable"):
                    proof.gate(ports, team, root, level="zut", base="zone-tip")
            else:
                assert proof.gate(ports, team, root, level="zut", base="zone-tip")["exit"] == 0
        assert ports.jin is outer
        with pytest.raises(JinIndexUnavailable, match="index unavailable"):
            proof.gate(ports, team, root, level="zut", base="zone-tip")
        with pytest.raises(JinIndexUnavailable, match="index unavailable"):
            proof.request_gate(ports, team, rec, "zone-tip")
        assert rec == {"tree": str(root), "wo": "request"}
        assert ports.jin is outer
        assert seen[0][0] is outer and seen[1][0] is outer
        assert seen[2][0] is inner and seen[3][0] is outer
        assert seen[4][0] is not outer
    assert ports.jin is previous
    with ports.jin_operation("recovery"):
        assert ports.jin is not outer
        assert proof.gate(ports, team, root, level="zut", base="zone-tip")["exit"] == 0
    assert ports.jin is previous
    assert [(folder, level, base) for _, folder, level, base in seen] == [
        (root, "zut", "zone-tip"), (other, "zut", "zone-tip"),
        (root, "zut", "zone-tip"), (root, "zut", "zone-tip"),
        (root, "zut", "zone-tip"), (root, "zut", "zone-tip"),
    ]


@pytest.mark.parametrize("case", ["retry-missing", "retry-existing", "retry-concurrent",
                                  "retry-error", "retry-error-concurrent", "zit", "validate-suite"])
def test_jin_operation_direct(operation_port, capsys, case):
    ports = operation_port(folder_case(here=Path("/bin")))
    team = RequestTeam(ports)
    team.m = {"land": {"jin": 2}, "env": {"TMPDIR": "/tmp"}}
    team.lab = False
    team.zones = {"orc": ["."]}
    ports.term_handlers = lambda *args: nullcontext()
    ports.manifest_scope = lambda manifest: nullcontext()
    ports.dispatch = lambda: (lambda manifest, create=True: team, landing_commands.commands(ports))
    ports.cwd = lambda: team.repo
    ports.history.zit_lock = lambda *args: nullcontext()
    ports.history.widen_folder = lambda *args, **kwargs: None
    ports.history_report = lambda *args: SimpleNamespace(stdout="zone-tip\n")
    ports.git_history.init(str(team.repo))
    ports.git_history.commit(str(team.repo), "base", allow_empty=True)
    ports.proc.programs["git"] = lambda call: (0, Result(0, b"tree-tip\n"))
    seen = []

    def refuse(root, *, level, base=None, env=None):
        seen.append((root, level))
        if case in ("retry-concurrent", "retry-error-concurrent"):
            changed = team.wo("R")
            changed["known_failure"]["retried"] = "concurrent"
            team.save_wo(changed)
        if case.startswith("retry-error"):
            raise RuntimeError("ordinary failure")
        raise JinIndexUnavailable("index unavailable")

    ports.jin = SimpleNamespace(prove=refuse)
    if case.startswith("retry-"):
        rec = {"wo": "R", "zone": "orc", "bookmark": "zone/orc", "tree": "/request",
               "workspace": "R", "known_failure": {"reason": "failure"}}
        if case != "retry-missing":
            rec["known_failure"]["retried"] = "previous"
        team.save_wo(rec)
        ports.files.ensure_folder(team.dir / "checks")
        ports.files.write_text(team.dir / "checks" / "R.jsonl", json.dumps({"tree": "tree-tip", "exit": 0}) + "\n")
        ports.clock.now = lambda: 0
        error = RuntimeError if case.startswith("retry-error") else JinIndexUnavailable
        with pytest.raises(error, match="ordinary failure" if error is RuntimeError else "index unavailable"):
            landing_commands.commands(ports)["join"](team, SimpleNamespace(wo="R"))
        if case in ("retry-concurrent", "retry-error-concurrent"):
            rec["known_failure"]["retried"] = "concurrent"
        elif case == "retry-error":
            retried = team.wo("R")["known_failure"]["retried"]
            assert datetime.fromisoformat(retried).timestamp() == 0
            rec["known_failure"]["retried"] = retried
        assert team.wo("R") == rec
        assert seen == [(Path("/request"), "zut")]
    else:
        ports.files.ensure_folder(team.root / "zwt" / "orc")
        argv = [str(team.manifest), case] + (["orc"] if case == "zit" else [])
        with pytest.raises(SystemExit) as stopped:
            main(lambda: ports, argv)
        assert stopped.value.code == 3
        output = capsys.readouterr()
        assert "index unavailable" in output.err
        assert "PASS" not in output.out and "FAIL" not in output.out
        assert seen == [(team.root / "zwt" / "orc" if case == "zit" else team.repo,
                         "zit" if case == "zit" else "rit")]
    assert not ports.files.exists(team.dir / "landed.log")
    assert not ports.files.exists(team.dir / "validation-results.jsonl")
    assert not ports.files.exists(team.dir / "findings.jsonl")
    assert team.notifications == []
    assert ports.operation is None


@pytest.fixture
def index_unavailable():
    return JinIndexUnavailable


@pytest.fixture
def operation_port():
    def install(ports):
        ports.operation = None
        ports.clock.new_sid = lambda: f"operation-{next(ids)}"
        ids = count(1)

        @contextmanager
        def scope(identity):
            previous = ports.operation
            ports.operation = identity
            try:
                yield
            finally:
                ports.operation = previous

        ports.jin_operation = scope
        return ports
    return install


@pytest.mark.parametrize("kind,locked", [("batch", False), ("single", True)])
def test_jin_operation_queue_reuse_ports(operation_port, kind, locked):
    root = Path("/land")
    ports = operation_port(queue_ports(root / "queue", root / "wo"))
    team = SimpleNamespace(m={"land": {"jin": 2}}, dir=root, v55=False, repo=root,
                           c=lambda key, default: default, wo=lambda name: {"branch": "zone/a"})
    path = root / "queue" / "one.json"
    entry = {"wo": "one", "wos": ["one"], "tip": "tip", "base": "base",
             "zones": [], "review": "land"}
    if kind == "batch":
        entry["integration"] = "owed"
    ports.files.write_text(root / "wo" / "one.json", "{}")
    ports.files.write_text(path, json.dumps(entry))
    ports.retry_gates_open = lambda team: False
    ports.moves_after_lock = lambda team: nullcontext()
    ports.lane_hold_moved_owed = lane_hold_moved_owed
    ports.lane_hold_moved = partial(lane_hold_moved, ports=ports)
    ports.lane_branch_head = lambda repo, branch: "tip"
    ports.queue_batch = lambda *args: False
    ports.lane_entry_refused = lambda *args: True
    seen = []

    def stop(identity):
        token = ports.files.lock(root / "lock", timeout=0)
        seen.append((identity, token is None))
        if token is not None:
            ports.files.unlock(token)
        raise RuntimeError("operation reached")

    ports.jin_operation = stop
    for _ in range(2):
        with pytest.raises(RuntimeError, match="operation reached"):
            advance_queue(team, ports=ports)
        assert json.loads(ports.files.read_text(path)) == entry
    assert len(seen) == 2 and all(identity for identity, _ in seen)
    assert seen[0][0] != seen[1][0]
    assert [held for _, held in seen] == [locked, locked]


@pytest.mark.parametrize("kind", ["recheck", "validation"])
def test_jin_operation_active_ticks_reuse_ports(operation_port, kind):
    seen = []

    def stop(*args, **kwargs):
        seen.append(ports.operation)
        raise RuntimeError("port reached")

    if kind == "recheck":
        ports = operation_port(queue_ports(Path("/land")))
        ports.buildq_dir = lambda: Path("/buildq/queue")
        ports.stage_sequence = count()
        ports.recheck_at = lambda *args: None
        ports.itest_lock = stop
        team = SimpleNamespace(m={"land": {"jin": 2}}, dir=Path("/land"))
        invoke = lambda: run_recheck_tick(team, [{"wo": "r", "M": "commit", "move": True}], ports=ports)
    else:
        ports = operation_port(validation_inputs())
        ports.files.temporary_folder = stop
        team = RequestTeam(ports)
        team.m = {"land": {"jin": 2, "v55": True}}
        team.v55 = True
        invoke = lambda: run_validation_tick(ports, team, {"local": True}, "commit")
    for _ in range(2):
        with pytest.raises(RuntimeError, match="port reached"):
            invoke()
        assert ports.operation is None
    assert all(seen) and len(set(seen)) == 2


@pytest.mark.parametrize("kind", ["retry", "moved"])
def test_jin_operation_retry_and_moved_reproof(operation_port, kind):
    ports = operation_port(folder_case(here=Path("/bin")))
    team = RequestTeam(ports)
    team.m = {"land": {"jin": 2}, "env": {"TMPDIR": "/tmp"}}
    roots = []
    ports.jin = SimpleNamespace(prove=lambda root, **kwargs: (
        roots.append((root, ports.operation, kwargs["base"])) or
        {"exit": 0, "tests": [], "findings": [], "refusal": None}
    ))
    folder = Path("/request")
    with ports.jin_operation("outer"):
        if kind == "retry":
            proof.gate(ports, team, folder, level="zut", base="tip-a")
            proof.gate(ports, team, folder, level="zut", base="tip-a")
            assert roots == [(folder, "outer", "tip-a"), (folder, "outer", "tip-a")]
        else:
            rec = {"tree": str(folder), "wo": "request"}
            proof.request_gate(ports, team, rec, "tip-a")
            assert ports.operation == "outer"
            proof.request_gate(ports, team, rec, "tip-b")
            assert ports.operation == "outer"
            assert [root for root, _, _ in roots] == [folder, folder]
            assert [base for _, _, base in roots] == ["tip-a", "tip-b"]
            assert all(identity and identity != "outer" for _, identity, _ in roots)
            assert roots[0][1] != roots[1][1]
    assert ports.operation is None


@pytest.mark.parametrize("which,error_kind", [("selection", "index"), ("proof", "index"),
                                                ("selection", "queue"), ("proof", "queue")])
def test_jin_operation_index_refusal_and_recovery(index_unavailable, operation_port, which, error_kind):
    ports = operation_port(folder_case(here=Path("/bin")))
    ports.files.ensure_folder("/tmp")
    team = RequestTeam(ports)
    team.m = {"land": {"jin": 2}, "env": {"TMPDIR": "/tmp"}}
    team.lab = False
    ports.git_history.init(str(team.repo))
    commit = ports.git_history.commit(str(team.repo), "base", allow_empty=True)
    roots = []
    fail = [True]
    error = index_unavailable if error_kind == "index" else JinQueueUnavailable

    class Jin:
        def tests_for(self, root, files, *, env=None):
            roots.append((root, ports.operation))
            if fail[0]:
                raise error("build queue unavailable")
            return [{"test": "test_a", "file": "test_a.py", "result_id": "r", "outcome": "pass"}]

        def prove(self, root, **kwargs):
            roots.append((root, ports.operation))
            if fail[0]:
                raise error("build queue unavailable")
            return {"exit": 0, "tests": [], "findings": [], "refusal": None}

    ports.jin = Jin()
    if which == "selection":
        invoke = lambda: base_red_filter.base_rows(ports, team, commit, ["test_a.py"])
    else:
        invoke = lambda: proof.prove_at(ports, team, commit, level="rit", base=None, faults=True)
    with ports.jin_operation("failed"):
        if error_kind == "queue" and which == "selection":
            assert invoke() == []
        else:
            expected = index_unavailable if error_kind == "index" else ToolFault
            with pytest.raises(expected, match="build queue unavailable"):
                invoke()
    assert team.notifications == []
    assert ports.operation is None
    fail[0] = False
    with ports.jin_operation("recovery"):
        answer = invoke()
    assert ports.operation is None
    assert answer == ([{"test": "test_a", "file": "test_a.py", "result_id": "r", "outcome": "pass"}]
                      if which == "selection" else {"exit": 0, "tests": [], "findings": [], "refusal": None})
    assert len(roots) == 2 and roots[0][0] != roots[1][0]
    assert [identity for _, identity in roots] == ["failed", "recovery"]
    assert all(not ports.files.exists(root.parent) for root, _ in roots)


def test_jin_operation_recheck_index_refusal_stays_pending(index_unavailable, operation_port):
    from dan.testing.landing_folders import refuse

    ports = operation_port(queue_ports(Path("/team/land")))
    ports.die = refuse
    ports.here = Path("/bin")
    ports.buildq_dir = lambda: Path("/buildq/queue")
    ports.stage_sequence = count()
    ports.itest_lock = partial(itest_lock, files=ports.files)
    ports.recheck_at = recheck_at
    ports.proc.programs["git"] = lambda call: (0, Result(0))
    team = RequestTeam(ports)
    team.m = {"land": {"jin": 2}, "env": {"TMPDIR": "/tmp"}}
    ports.files.ensure_folder(team.dir / "itest")
    row = {"wo": "request", "M": "commit", "move": True, "zones": [], "overlapping": []}
    path = team.dir / "recheck.jsonl"
    ports.files.write_text(path, json.dumps(row) + "\n")

    def refuse(root, *, level, base=None, env=None):
        raise index_unavailable("index unavailable")

    ports.jin = SimpleNamespace(prove=refuse)
    assert run_recheck_tick(team, [row], ports=ports) is None
    assert json.loads(ports.files.read_text(path)) == row
    assert not ports.files.exists(team.dir / "integration-results.jsonl")
    assert not ports.files.glob(Path("/buildq/restart/stages"), "*.json")
    token = ports.files.lock(team.dir / "itest.lock", timeout=0)
    assert token is not None
    ports.files.unlock(token)
    assert ports.operation is None
    assert team.notifications == []


def test_jin_operation_refusal_does_not_credit_request(index_unavailable, operation_port):
    ports = operation_port(folder_case(here=Path("/bin")))
    team = RequestTeam(ports)
    team.m = {"land": {"jin": 2}, "env": {"TMPDIR": "/tmp"}}
    rec = {"tree": "/request", "wo": "request"}
    team.save_wo(rec)
    before = ports.files.read_text(team.wo_file("request"))

    def refuse(root, *, level, base=None, env=None):
        raise index_unavailable("build queue unavailable")

    ports.jin = SimpleNamespace(prove=refuse)
    with ports.jin_operation("outer"):
        with pytest.raises(index_unavailable, match="build queue unavailable"):
            proof.request_gate(ports, team, rec, "zone-tip")
        assert ports.operation == "outer"
    assert ports.files.read_text(team.wo_file("request")) == before
    saved = json.loads(before)
    assert "result_ids" not in rec and "joined" not in saved and "joined_tip" not in saved
    assert team.notifications == []


@pytest.mark.parametrize("kind", ["disabled-recheck", "active-validation-disabled", "idle-validation", "idle-validation-disabled"])
def test_jin_operation_disabled_and_idle(operation_port, kind):
    if kind == "disabled-recheck":
        ports = operation_port(queue_ports(Path("/land")))
        ports.buildq_dir = lambda: Path("/buildq/queue")
        ports.stage_sequence = count()
        ports.recheck_at = lambda *args: None
        ports.itest_lock = lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("port reached"))
        team = SimpleNamespace(m={"land": {"jin": 0}}, dir=Path("/land"))
        invoke = lambda: run_recheck_tick(team, [{"wo": "r", "M": "commit", "move": True}], ports=ports)
        expected = "port reached"
    else:
        ports = operation_port(validation_inputs())
        team = RequestTeam(ports)
        team.m = {"land": {"jin": 2 if kind == "idle-validation" else 0, "v55": True}}
        team.v55 = True
        row = {"commit": "commit", "result": "pass", "tests": [], "result_ids": ["proof"]}
        if kind == "active-validation-disabled":
            ports.buildq_dir = lambda: Path("/buildq/queue")
            ports.files.ensure_folder("/validation/.git")
            ports.proc.programs["git"] = lambda call: (_ for _ in ()).throw(RuntimeError("port reached"))
        else:
            ports.files.write_text(team.dir / "validation-results.jsonl", json.dumps(row) + "\n")
        invoke = lambda: run_validation_tick(ports, team, {"local": True, "path": "/validation"}, "commit")
        expected = "port reached" if kind == "active-validation-disabled" else None
    ports.jin_operation = lambda identity: pytest.fail("operation was opened")
    ports.jin = SimpleNamespace(prove=lambda *args, **kwargs: pytest.fail("Jin was called"))
    if expected:
        with pytest.raises(RuntimeError, match=expected):
            invoke()
    else:
        assert invoke() == (row, None)


@pytest.mark.parametrize("refuse_moved", [False, True], ids=["clean", "refused-after-move"])
def test_jin_operation_fold_moved_reproof(operation_port, refuse_moved):
    ports = operation_port(folder_case(here=Path("/bin")))
    team = RequestTeam(ports)
    team.m = {"land": {"jin": 2}, "env": {"TMPDIR": "/tmp"}}
    events = []
    zone = ["zone-a"]

    def git(call):
        assert call.argv[1] == "rev-parse"
        value = "request-tip" if call.argv[2] == "HEAD" else zone[0]
        return 0, Result(0, (value + "\n").encode())

    def join(repo, folder, fix, key, **kwargs):
        events.append(("join", ports.operation))
        if len([event for event in events if event[0] == "join"]) == 1:
            zone[0] = "zone-b"
            return JoinResult("moved", {})
        zone[0] = "zone-c"
        return JoinResult("joined", {})

    def prove(root, *, level, base=None, env=None):
        events.append(("proof", ports.operation, root, level, base))
        if refuse_moved and base == "zone-b":
            raise JinIndexUnavailable("index unavailable")
        return {"exit": 0, "tests": [], "findings": [], "refusal": None}

    ports.proc.programs["git"] = git
    ports.history.join = join
    ports.jin = SimpleNamespace(prove=prove)
    with ports.jin_operation("outer"):
        with pytest.raises(JinIndexUnavailable, match="index unavailable") if refuse_moved else nullcontext():
            result = fold._join_fix(ports, team, "/fix", "fix", "zone/app", {}, "fold app")
            assert result.status == "joined"
        assert ports.operation == "outer"
    assert ports.operation is None
    proofs = [event for event in events if event[0] == "proof"]
    assert [(event[2], event[3], event[4]) for event in proofs] == [
        (Path("/fix"), "zut", "zone-a"), (Path("/fix"), "zut", "zone-b")]
    assert proofs[0][1] == "outer"
    assert proofs[1][1] and proofs[1][1] != "outer"
    assert [event[0] for event in events] == (["proof", "join", "proof"] if refuse_moved
                                               else ["proof", "join", "proof", "join"])
    assert all(event[1] == "outer" for event in events if event[0] == "join")


def test_jin_operation_queue_batch_index_refusal_stays_pending(operation_port):
    root = Path("/land")
    ports = operation_port(queue_ports(root / "queue", root / "wo"))
    team = SimpleNamespace(m={"land": {"jin": 2}}, dir=root, v55=False, repo=root,
                           c=lambda key, default: default, wo=lambda name: {"branch": "zone/a"})
    path = root / "queue" / "one.json"
    entry = {"wo": "one", "wos": ["one"], "tip": "tip", "base": "base",
             "zones": [], "review": "land", "integration": "owed"}
    ports.files.write_text(root / "wo" / "one.json", "{}")
    ports.files.write_text(path, json.dumps(entry))
    ports.retry_gates_open = lambda team: False
    ports.moves_after_lock = lambda team: nullcontext()
    ports.lane_hold_moved_owed = lane_hold_moved_owed
    ports.lane_hold_moved = partial(lane_hold_moved, ports=ports)
    ports.lane_branch_head = lambda repo, branch: "tip"
    seen = []

    def refuse(*args):
        token = ports.files.lock(root / "lock", timeout=0)
        seen.append((ports.operation, token is not None))
        if token is not None:
            ports.files.unlock(token)
        raise JinIndexUnavailable("index unavailable")

    ports.queue_batch = refuse
    assert advance_queue(team, ports=ports) is False
    assert len(seen) == 1 and seen[0][0] and seen[0][1]
    assert json.loads(ports.files.read_text(path)) == entry
    assert ports.operation is None
    token = ports.files.lock(root / "lock", timeout=0)
    assert token is not None
    ports.files.unlock(token)


def test_jin_operation_validation_index_refusal_retries_same_tip(operation_port):
    ports = operation_port(validation_inputs())
    ports.here = Path("/bin")
    ports.git_history = FakeGit(ports.clock, files=ports.files)
    ports.files.ensure_folder("/tmp")
    team = RequestTeam(ports)
    team.m = {"land": {"jin": 2, "v55": True}, "env": {"TMPDIR": "/tmp"}}
    team.v55 = True
    team.lab = False
    ports.git_history.init(str(team.repo))
    commit = ports.git_history.commit(str(team.repo), "base", allow_empty=True)
    seen = []

    def refuse(root, *, level, base=None, env=None):
        seen.append((root, ports.operation, level, base))
        raise JinIndexUnavailable("index unavailable")

    ports.jin = SimpleNamespace(prove=refuse)
    for _ in range(2):
        row, _ = run_validation_tick(ports, team, {"local": True}, commit)
        assert row["commit"] == commit
        assert row["result"] == "could not run"
        assert row["tests"] == [] and "result_ids" not in row
        assert ports.operation is None
    assert len(seen) == 2 and seen[0][1] != seen[1][1]
    assert all(identity and level == "rit" and base == commit + "^" for _, identity, level, base in seen)
    rows = [json.loads(line) for line in ports.files.read_text(team.dir / "validation-results.jsonl").splitlines()]
    assert len(rows) == 1 and rows[0]["result"] == "could not run"
    assert not ports.files.exists(team.dir / "findings.jsonl")
    assert team.notifications == []
