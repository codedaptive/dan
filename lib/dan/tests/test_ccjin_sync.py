# codechi:test zut
import json
import os
from pathlib import Path
from uuid import uuid4

import pytest

from dan.adapters.ccjin import Ccjin
from dan.model.errors import JinError, ProcessError
from dan.model.process import Result
from dan.paths.env_name import env_name


@pytest.fixture(autouse=True)
def clean_ccting_env(monkeypatch):
    monkeypatch.delenv(env_name("CODETEAM_CCTING"), raising=False)


class Proc:
    def __init__(self, failures=(), proof_exits=()):
        self.events = []
        self.failures = list(failures)
        self.proof_exits = list(proof_exits)
        self.child_env = None

    def run(self, argv, *, cwd=None, env=None, stdout_log=None, stderr_log=None, **kwargs):
        argv = tuple(argv)
        if Path(argv[0]).name == "ccting":
            self.events.append(("sync", cwd, argv))
            outcome = self.failures.pop(0) if self.failures else 0
            if outcome == "missing":
                raise ProcessError("missing ccting")
            self.events.append(("sync-done", cwd, outcome))
            if outcome == "building":
                return Result(0, b"Syncing Ting\nTing is building the index for /repo. It is not ready yet.")
            return Result(outcome)
        verb = argv[1]
        self.events.append((verb, cwd, argv))
        self.child_env = dict(env or {})
        if verb == "tests-for":
            answer = {"version": 1, "tests": []}
        elif verb == "proven":
            answer = {"exit": 0, "findings": []}
        else:
            code = self.proof_exits.pop(0) if self.proof_exits else 0
            answer = {"exit": code, "inventory": None, "answered": 0, "ran": 0,
                      "remaining": 0, "tests": [], "refusal": None, "findings": [], "feedback": []}
        if stdout_log is not None:
            Path(stdout_log).write_bytes(json.dumps(answer).encode())
        if stderr_log is not None:
            Path(stderr_log).write_bytes(b"")
        return Result(answer.get("exit", 0), json.dumps(answer).encode())

    def start_job(self, argv, *, cwd=None, env=None, **kwargs):
        self.events.append(("start-prove", cwd, tuple(argv)))
        self.child_env = dict(env or {})
        return 41


def invoke(jin, verb, root, env=None):
    if verb == "tests_for":
        return jin.tests_for(root, ["src/a.py"], env=env)
    if verb == "start_prove":
        return jin.start_prove(root, level="zut", env=env or {}, log="job.log", nice=0)
    return getattr(jin, verb)(root, level="zut", env=env)


def event_names(proc):
    return [event[0] for event in proc.events]


def test_start_prove_syncs_before_starting_legacy_adapter(tmp_path):
    proc = Proc()
    assert invoke(Ccjin(proc, "ccjin"), "start_prove", tmp_path) == 41
    assert event_names(proc) == ["sync", "sync-done", "start-prove"]


@pytest.mark.parametrize("verb", ["tests_for", "proven", "prove", "start_prove"])
@pytest.mark.parametrize("ambient,child,binary", [
    pytest.param(None, None, "ccting", id="default"),
    pytest.param("/ambient/ccting", None, "/ambient/ccting", id="ambient-only"),
    pytest.param("/ambient/ccting", "/tools/ccting", "/tools/ccting", id="child-overrides-ambient"),
])
def test_jin_waits_for_sync_before_dispatch(tmp_path, monkeypatch, verb, ambient, child, binary):
    from dan.adapters.ting_sync import TingSync

    env = {}
    if ambient:
        monkeypatch.setenv(env_name("CODETEAM_CCTING"), ambient)
    if child:
        env[env_name("CODETEAM_CCTING")] = child
    proc = Proc()
    invoke(Ccjin(proc, "ccjin", sync=TingSync(proc, operation_id=str(uuid4()))), verb, tmp_path, env)
    assert event_names(proc) == ["sync", "sync-done", verb.replace("_", "-")]
    assert proc.events[0][1] == str(tmp_path)
    assert proc.events[0][2][:2] == (binary, "sync")


@pytest.mark.parametrize("verbs", [
    ("start_prove", "tests_for", "proven", "prove"),
    ("tests_for", "tests_for", "proven", "prove"),
    ("start_prove", "start_prove", "start_prove", "start_prove", "start_prove"),
])
def test_batch_shares_sync_across_fresh_adapters_and_retries(tmp_path, verbs):
    from dan.adapters.ting_sync import TingSync

    proc = Proc()
    batch = TingSync(proc, operation_id=str(uuid4()))
    for verb in verbs:
        invoke(Ccjin(proc, "ccjin", sync=batch), verb, tmp_path)
    assert event_names(proc) == ["sync", "sync-done", *[verb.replace("_", "-") for verb in verbs]]


@pytest.mark.parametrize("exit_code", [4, 5])
def test_prove_retries_in_same_batch_after_refusal(tmp_path, exit_code):
    from dan.adapters.ting_sync import TingSync

    proc = Proc(proof_exits=[exit_code, 0])
    batch = TingSync(proc, operation_id=str(uuid4()))
    assert invoke(Ccjin(proc, "ccjin", sync=batch), "prove", tmp_path)["exit"] == exit_code
    assert invoke(Ccjin(proc, "ccjin", sync=batch), "prove", tmp_path)["exit"] == 0
    assert event_names(proc) == ["sync", "sync-done", "prove", "prove"]


def test_batch_keys_real_roots_and_new_operations(tmp_path):
    from dan.adapters.ting_sync import TingSync

    root, detached, alias = tmp_path / "tree", tmp_path / "detached", tmp_path / "alias"
    root.mkdir()
    detached.mkdir()
    alias.symlink_to(root, target_is_directory=True)
    proc = Proc()
    batch = TingSync(proc, operation_id=str(uuid4()))
    for target in (root, alias, detached):
        invoke(Ccjin(proc, "ccjin", sync=batch), "tests_for", target)
    invoke(Ccjin(proc, "ccjin", sync=TingSync(proc, operation_id=str(uuid4()))), "tests_for", root)
    assert event_names(proc) == ["sync", "sync-done", "tests-for", "tests-for", "sync", "sync-done",
                                 "tests-for", "sync", "sync-done", "tests-for"]


def test_empty_selection_does_not_start_any_process(tmp_path):
    from dan.adapters.ting_sync import TingSync

    proc = Proc()
    assert Ccjin(proc, "ccjin", sync=TingSync(proc, operation_id=str(uuid4()))).tests_for(tmp_path, []) == []
    assert proc.events == []


@pytest.mark.parametrize("verb", ["tests_for", "proven", "prove", "start_prove"])
@pytest.mark.parametrize("failure", [1, "missing", "building"])
def test_sync_failure_stays_unavailable_for_operation_and_real_root(tmp_path, verb, failure):
    from dan.adapters.ting_sync import TingSync
    from dan.model.jin_index_unavailable import JinIndexUnavailable

    root, other, alias = tmp_path / "tree", tmp_path / "other", tmp_path / "alias"
    root.mkdir()
    other.mkdir()
    alias.symlink_to(root, target_is_directory=True)
    proc = Proc([failure])
    batch = TingSync(proc, operation_id=str(uuid4()))
    for target in (root, root, alias, root):
        with pytest.raises(JinIndexUnavailable) as error:
            invoke(Ccjin(proc, "ccjin", sync=batch), verb, target)
        assert isinstance(error.value, JinError)
    assert event_names(proc) == (["sync"] if failure == "missing" else ["sync", "sync-done"])
    invoke(Ccjin(proc, "ccjin", sync=batch), verb, other)
    invoke(Ccjin(proc, "ccjin", sync=TingSync(proc, operation_id=str(uuid4()))), verb, root)
    assert event_names(proc)[-6:] == ["sync", "sync-done", verb.replace("_", "-"),
                                     "sync", "sync-done", verb.replace("_", "-")]
    assert [event[1] for event in proc.events if event[0] == "sync"] == [str(root), str(other), str(root)]


@pytest.mark.parametrize("scenario", ["matching", "explicit", "root-mismatch", "operation-mismatch", "stale",
                                      "wrong-parent"])
@pytest.mark.parametrize("verb", ["prove", "start_prove"])
def test_before_slot_consumes_only_matching_one_launch_handoff(tmp_path, monkeypatch, scenario, verb):
    from dan.adapters.ting_sync import TingSync

    root, other = tmp_path / "tree", tmp_path / "other"
    root.mkdir()
    other.mkdir()
    proc, operation = Proc(), str(uuid4())
    batch = TingSync(proc, operation_id=operation)
    invoke(Ccjin(proc, "ccjin", sync=batch, slot=True), verb, root, {"KEEP": "yes"})
    env = proc.child_env
    assert env["KEEP"] == "yes"
    monkeypatch.setattr(os, "getppid", lambda: os.getpid() if scenario != "wrong-parent" else os.getpid() + 1)
    target = other if scenario == "root-mismatch" else root
    if scenario in ("explicit", "operation-mismatch"):
        child = TingSync(proc, operation_id=operation if scenario == "explicit" else str(uuid4()))
    else:
        child = TingSync.for_slot(proc, env, operation_id=str(uuid4()))
    if scenario == "stale":
        assert child.before_slot(root, env) is True
        child = TingSync.for_slot(proc, env, operation_id=str(uuid4()))
    before = event_names(proc).count("sync")
    assert child.before_slot(target, env) is True
    assert env == {"KEEP": "yes"}
    assert event_names(proc).count("sync") - before == (0 if scenario in ("matching", "explicit") else 1)


@pytest.mark.parametrize("verb,slot,inherited,failure", [
    pytest.param("prove", False, True, 0, id="prove-direct-inherited"),
    pytest.param("start_prove", False, True, 0, id="start-prove-direct-inherited"),
    pytest.param("proven", True, False, 0, id="proven-slot-clean"),
    pytest.param("proven", True, True, 0, id="proven-slot-inherited"),
    pytest.param("proven", True, True, 1, id="proven-slot-inherited-sync-failure"),
])
def test_dispatch_without_handoff_does_not_mutate_caller(tmp_path, verb, slot, inherited, failure):
    from dan.adapters.ting_sync import TingSync
    from dan.model.jin_index_unavailable import JinIndexUnavailable

    proc = Proc()
    batch = TingSync(proc, operation_id=str(uuid4()))
    invoke(Ccjin(proc, "ccjin", sync=batch, slot=True), "start_prove", tmp_path, {"KEEP": "yes"})
    handoff = proc.child_env
    assert handoff != {"KEEP": "yes"}
    env = dict(handoff) if inherited else {"KEEP": "yes"}
    original = dict(env)
    proc.events.clear()
    proc.failures = [failure]
    jin = Ccjin(proc, "ccjin", sync=TingSync(proc, operation_id=str(uuid4())), slot=slot)
    if failure:
        with pytest.raises(JinIndexUnavailable):
            invoke(jin, verb, tmp_path, env)
        assert env == original
        assert event_names(proc) == ["sync", "sync-done"]
        return
    invoke(jin, verb, tmp_path, env)
    assert env == original
    assert proc.child_env == {"KEEP": "yes"}
    assert event_names(proc) == ["sync", "sync-done", verb.replace("_", "-")]
    if slot:
        for later in ("prove", "tests_for", "start_prove"):
            invoke(jin, later, tmp_path, env)
            assert env == original
            assert proc.child_env.keys() == handoff.keys()
            assert proc.child_env["KEEP"] == "yes"
        assert event_names(proc)[3:] == ["prove", "tests-for", "start-prove"]


@pytest.mark.parametrize("failure", [1, "missing", "building"])
def test_before_slot_failure_cannot_be_overridden_by_handoff(tmp_path, monkeypatch, failure):
    from dan.adapters.ting_sync import TingSync
    from dan.model.jin_index_unavailable import JinIndexUnavailable

    proc, operation = Proc([failure]), str(uuid4())
    batch = TingSync(proc, operation_id=operation)
    env = {"KEEP": "yes"}
    assert batch.before_slot(tmp_path, env) is False
    assert batch.before_slot(tmp_path, env) is False
    parent = Proc()
    invoke(Ccjin(parent, "ccjin", sync=TingSync(parent, operation_id=operation), slot=True),
           "start_prove", tmp_path, {"KEEP": "yes"})
    monkeypatch.setattr(os, "getppid", lambda: os.getpid())
    env = parent.child_env
    assert batch.before_slot(tmp_path, env) is False
    assert env == {"KEEP": "yes"}
    assert batch.before_slot(tmp_path, env) is False
    with pytest.raises(JinIndexUnavailable):
        invoke(Ccjin(proc, "ccjin", sync=batch), "start_prove", tmp_path)
    assert event_names(proc) == (["sync"] if failure == "missing" else ["sync", "sync-done"])
