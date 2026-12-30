import json
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.model.policy_fault import PolicyFault

_REF = "refs/heads/zone/2.x/app"


class _Interrupted(Exception):
    pass


def record_calls(observer, target, name: str) -> list:
    original, calls = getattr(target, name), []

    def forward(*args, **kwargs):
        calls.append((args, kwargs))
        return original(*args, **kwargs)

    observer.setattr(target, name, forward)
    return calls


def attribute_commands(setup: SimpleNamespace, monkeypatch) -> None:
    original = setup.command

    def command(*args):
        if args[0] not in ("join", "zit"):
            return original(*args)
        with monkeypatch.context() as context:
            context.setenv("CODETEAM_SESSION", "join-performer" if args[0] == "join" else "test-performer")
            context.setattr(setup.ports.clock, "now", lambda: 1735689600.0 if args[0] == "join" else 1735776000.0)
            return original(*args)

    setup.command = command


def advance_and_close(setup: SimpleNamespace, tree: Path, *, tmp_path: Path, monkeypatch, capsys, kind: str) -> None:
    ports, policy = setup.ports, setup.ports.feature_policy
    store = Path(ports.promotion_store)
    if kind == "reporting":
        receipt, revision = _advance_zone(setup)
    else:
        receipt = setup.team.wo("a")["join_receipt"].copy()
        revision = receipt["revision"]
        assert revision == setup.git(setup.repo, "rev-parse", "zone/app")
    with monkeypatch.context() as observer:
        reports, failures = _record_reports(observer, policy)
        pushes = record_calls(observer, ports.git_history, "push_ref")
        remote_refs = ports.git_history.remote_refs

        def readback(*args, **kwargs):
            answer = remote_refs(*args, **kwargs)
            if answer.get(_REF) == revision:
                ports.clock.now = lambda: 1735862400.0
            return answer

        observer.setattr(ports.git_history, "remote_refs", readback)
        removals = record_calls(observer, ports.history, "remove_folder")
        attempts = _interrupt_first_close(observer, policy)
        interrupted = False
        try:
            setup.command("zit", "app")
        except _Interrupted:
            interrupted = True
        output = capsys.readouterr()
        assert store == Path(ports.promotion_store) and store.is_dir()
        assert len(pushes) == 1 and pushes[0][0][2:4] == (_REF, revision)
        assert _remote_tip(setup) == revision
        assert setup.team.wo("a")["join_receipt"] == receipt
        assert (receipt["at"], receipt["actor"]) == ("2025-01-01T00:00:00Z", "join-performer")
        readback_receipt = setup.team.wo("a")["push_readback"]
        assert readback_receipt == {"revision": revision, "ref": _REF, "sha": revision,
                                    "at": "2025-01-03T00:00:00Z", "actor": "test-performer"}
        saved = setup.team.wo("a")["verified_close"]
        stored = policy.stored_results("a", store=store)
        test_result = next(result for result in stored.results if result.name == "zone-test")
        assert (test_result.at, test_result.actor) == ("2025-01-02T00:00:00Z", "test-performer")
        evidence = tmp_path / "a-close-evidence.json"
        evidence.write_text(json.dumps({"join_receipt": receipt, "verified_close": saved,
                                        "readback": {"ref": _REF, "sha": _remote_tip(setup)}}))
        replay = _Replay(setup, tree, capsys, tmp_path / "make-runs", receipt, saved,
                         _check_saved_proof(setup, store, saved, revision), (reports, attempts, pushes, removals))
        expected = [
            ("report_join", ("a",), {"store": ports.promotion_store, "revision": receipt["revision"],
                                     "set": receipt["set"], "at": receipt["at"], "actor": receipt["actor"]}),
            ("report_zone_test", ("a",), {"store": ports.promotion_store, "revision": revision,
                                          "at": test_result.at, "actor": test_result.actor}),
            ("report_push_verified", ("a",), {"store": ports.promotion_store, "pushed": revision,
                                             "remote": readback_receipt["sha"], "at": readback_receipt["at"],
                                             "actor": readback_receipt["actor"]}),
        ]
        if kind == "reporting":
            assert not interrupted
            assert failures == [("report_zone_test", "evidence-missing")]
            assert reports == expected[:2]
            replay.fail_refused_report(failures, expected, output.err, evidence, expected_refusal=True)
            return
        if failures:
            replay.fail_refused_report(failures, expected, output.err, evidence)
        assert reports == expected
        assert interrupted and len(attempts) == 1
        assert saved["kind"] == kind
        replay.check_close()
        assert reports == expected


def _advance_zone(setup: SimpleNamespace) -> tuple[dict, str]:
    git, repo = setup.git, setup.repo
    receipt = setup.team.wo("a")["join_receipt"].copy()
    joined = receipt["revision"]
    assert joined == git(repo, "rev-parse", "zone/app")
    advanced = git(repo, "commit-tree", git(repo, "rev-parse", f"{joined}^{{tree}}"),
                   "-p", joined, "-m", "advance scratch zone")
    git(repo, "update-ref", "refs/heads/zone/app", advanced, joined)
    assert joined != advanced
    assert git(repo, "rev-parse", "zone/app") == advanced
    assert git(repo, "merge-base", joined, advanced) == joined
    assert setup.team.wo("a")["join_receipt"] == receipt
    return receipt, advanced


def _record_reports(observer, policy) -> tuple[list, list]:
    reports, failures = [], []

    def observe(method: str) -> None:
        original = getattr(policy, method)

        def forward(*args, **kwargs):
            reports.append((method, args, kwargs))
            try:
                return original(*args, **kwargs)
            except PolicyFault as error:
                failures.append((method, error.outcome))
                raise

        observer.setattr(policy, method, forward)

    for method in ("report_join", "report_zone_test", "report_push_verified"):
        observe(method)
    return reports, failures


def _interrupt_first_close(observer, policy) -> list:
    original, attempts = policy.close, []

    def forward(*args, **kwargs):
        attempts.append((args, kwargs))
        if len(attempts) == 1:
            raise _Interrupted()
        return original(*args, **kwargs)

    observer.setattr(policy, "close", forward)
    return attempts


def _remote_tip(setup: SimpleNamespace) -> str:
    return setup.git(setup.repo, "ls-remote", str(setup.remote), _REF).split()[0]


def _landing_rows(setup: SimpleNamespace) -> list[dict]:
    return [json.loads(line) for line in (setup.team.dir / "landed.log").read_text().splitlines()]


def _check_saved_proof(setup: SimpleNamespace, store: Path, saved: dict, revision: str) -> dict[Path, bytes]:
    assert (saved["revision"], saved["ref"], saved["sha"]) == (revision, _REF, revision)
    zit = next(row for row in reversed(_landing_rows(setup)) if row.get("zit") == "zone/app" and row.get("commit") == revision)
    assert zit["passed"] and zit["result_ids"]
    native_records = {Path(name): Path(name).read_bytes() for name in zit["result_ids"]}
    for path, content in native_records.items():
        assert path.name.startswith(".test-record-")
        record = json.loads(content)
        assert (record["result"], record["exit"], record["group"], record["commit"]) == (
            "PASS", 0, "integration", revision)
    stored = setup.ports.feature_policy.stored_results("a", store=store)
    results = {result.id: result for result in stored.results}
    tested, pushed = (results[item] for item in saved["ids"])
    assert (tested.name, tested.outcome, tested.revision, tested.scope) == ("zone-test", "pass", revision, "app")
    assert tested.evidence == tuple(zit["result_ids"])
    assert (pushed.name, pushed.outcome, pushed.revision, pushed.scope) == ("push-verified", "pass", revision, "app")
    assert f"ref={_REF}" in pushed.evidence and f"sha={revision}" in pushed.evidence
    assert f"zone-test-id={tested.id}" in pushed.evidence
    return native_records


@dataclass
class _Replay:
    setup: SimpleNamespace
    tree: Path
    capsys: pytest.CaptureFixture
    make_runs: Path
    receipt: dict
    saved: dict
    native_records: dict[Path, bytes]
    calls: tuple[list, list, list, list]

    @property
    def store(self) -> Path:
        return Path(self.setup.ports.promotion_store)

    def check_close(self) -> None:
        _, attempts, pushes, removals = self.calls
        policy, saved = self.setup.ports.feature_policy, self.saved
        assert self.tree.exists() == (saved["kind"] == "clean-failed")
        assert attempts[0][1]["disposition"].kind == saved["kind"]
        if saved["kind"] == "clean-failed":
            assert attempts[0][1]["disposition"].error == saved["error"]
        runs = self.make_runs.read_text()
        assert self._history() == self._due_history()
        assert self._read_state() == "open"
        self._check_live_receipt()
        stored = policy.stored_results("a", store=self.store)
        effect_counts = (len(pushes), len(removals))
        self.setup.command("zit", "app")
        assert policy.stored_results("a", store=self.store) == stored
        assert self._history() == self._due_history()
        assert self.make_runs.read_text() == runs
        assert (len(pushes), len(removals)) == effect_counts
        self._check_native_records()
        assert len(attempts) == 2
        assert attempts[1][1]["disposition"] == attempts[0][1]["disposition"]
        assert tuple(attempts[1][1]["evidence"]) == tuple(saved["ids"])
        assert policy.order_state("a", store=self.store) == "closed"
        assert policy.close_evidence("a", store=self.store) == tuple(saved["ids"])
        if saved["kind"] == "clean-failed":
            self._check_live_receipt()
        else:
            assert not self.setup.ports.files.exists(self.setup.team.wo_file("a"))
            landed = [(row["commit"], row["ref"], row["sha"]) for row in _landing_rows(self.setup)
                      if row.get("landed") == "a"]
            assert landed == [(saved["revision"], saved["ref"], saved["sha"])]

    def fail_refused_report(self, failures: list, expected: list, errors: str, evidence: Path,
                            *, expected_refusal: bool = False) -> None:
        reports, attempts, _, removals = self.calls
        method, outcome = failures[0]
        refused = f"{method} for a refused with {outcome}; evidence: {evidence}\n{errors}"
        assert len(failures) == 1 and reports == expected[:len(reports)] and reports[-1][0] == method, refused
        diagnostic = f"held a: order not finished: {outcome}"
        assert any(line == diagnostic or line.startswith(f"{diagnostic} ") for line in errors.splitlines()), refused
        assert not attempts and not removals and self.tree.is_dir(), refused
        assert self.saved["kind"] == "reporting", refused
        assert self._history() == self._due_history()[:len(reports) - 1], refused
        if not expected_refusal:
            pytest.fail(refused)

    def _history(self) -> list[tuple[str, str]]:
        history = self.setup.ports.feature_policy.lifecycle_facts("a", store=self.store)
        return [(fact.kind, fact.pushed if fact.kind == "push-verified" else fact.revision) for fact in history]

    def _due_history(self) -> list[tuple[str, str]]:
        advanced = self.saved["revision"]
        return [("join", self.receipt["revision"]), ("zone-test-pass", advanced), ("push-verified", advanced)]

    def _check_live_receipt(self) -> None:
        record = self.setup.team.wo("a")
        assert record["join_receipt"] == self.receipt and record["verified_close"] == self.saved

    def _check_native_records(self) -> None:
        assert all(path.read_bytes() == content for path, content in self.native_records.items())

    def _read_state(self) -> str:
        try:
            return self.setup.ports.feature_policy.order_state("a", store=self.store)
        except PolicyFault as fault:
            if fault.outcome != "unreadable-json":
                raise
            self._check_unreadable_state()
            pytest.fail(f"qualification failed for order a: public order_state mapping gap; fault outcome: {fault.outcome}")

    def _snapshot(self) -> tuple:
        policy, store = self.setup.ports.feature_policy, self.store
        return (store, store.stat().st_ino, policy.order("a", store=store), self._history(),
                policy.stored_results("a", store=store), self.tree.exists(),
                [len(calls) for calls in self.calls], self.make_runs.read_text())

    def _check_unreadable_state(self) -> None:
        before = self._snapshot()
        with pytest.raises(SystemExit) as refusal:
            self.setup.command("zit", "app")
        assert refusal.value.code == 3 and refusal.value.rule == "proof-unavailable"
        assert "proof-unavailable a: order_state: unreadable-json" in self.capsys.readouterr().err
        assert self._snapshot() == before
        self._check_live_receipt()
        assert _remote_tip(self.setup) == self.saved["sha"]
        self._check_native_records()
