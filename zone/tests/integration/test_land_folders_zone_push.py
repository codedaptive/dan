# codechi:test zit
import json
import sys
from dataclasses import dataclass, is_dataclass
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.fakes.team import RequestTeam
from dan.model.errors import GitError, JjError, ProcessError
from dan.model.policy_fault import PolicyFault
from dan.model.policy_result import PolicyResult
from dan.model.process import Result
from dan.testing.landing_folders import folder_case


@pytest.mark.parametrize("case", [
    "landed", "uncontained", "unmatched", "replayed", "findings-held", "agent-clean", "agent-lookup-error", "agent-dirty",
    "agent-unique", "agent-unrecorded",
    "remove-fails", "unset", "unknown-remote", "mismatch", "missing-receipt", "stale-receipt", "close-refused",
    "ordinary-checkpoint-no-store", "saved-revision-missing-sibling",
    "closed-order",
    "Authentication failed", "could not read from remote",
    "does not appear to be a git repository", "Permission denied", "other git failure",
])
def test_land_zone(case, capsys, monkeypatch):
    @dataclass(frozen=True)
    class CloseDisposition:
        kind: str
        error: str = ""
        kept: tuple[str, ...] = ()

    module = ModuleType("dan.model.close_disposition")
    module.CloseDisposition = CloseDisposition
    monkeypatch.setitem(sys.modules, module.__name__, module)
    from dan.landing.folders.zone_push import land_zone
    from dan.landing.shared.seat_recipient import seat_recipient

    ports = folder_case(now=lambda: "now", security_findings=lambda _: [])
    ports.env["CODETEAM_SESSION"] = "test-performer"
    monkeypatch.setattr(ports.clock, "now", lambda: 1735776000.0)
    team = RequestTeam(ports)
    team.m["land"] = {"enabled": True, "zone_remote": "/remote"}
    git = ports.git_history
    repo = str(team.repo)
    git.init(repo)
    git.init("/remote")
    base = git.commit(repo, "base", allow_empty=True)
    commit = git.commit(repo, "zone tip", allow_empty=True)
    if case in ("replayed", "unmatched"):
        git.working(repo).files["change"] = b"joined work"
        git.stage(repo, ("change",))
        request_tip = git.commit_tree(repo, git.write_tree(repo), (base,), "request change")
        if case == "replayed":
            commit = git.commit(repo, "replayed change")
    receipt = "zone-receipt-actual"
    if case != "missing-receipt":
        team.log({"time": "now", "zit": "zone/app", "commit": base if case == "stale-receipt" else commit,
                  "result_ids": [receipt], "passed": True, "exit": 0})
    events, stored = [], {}
    ports.promotion_store = None if case == "ordinary-checkpoint-no-store" else team.root / "ccwko/store"
    ports.actor = "land"

    def record_result(order, result, *, store):
        assert store == ports.promotion_store and isinstance(result, PolicyResult)
        events.append(("record", order, result))
        stored.setdefault(order, []).append(result)

    def stored_results(order, *, store):
        assert store == ports.promotion_store
        events.append(("read", order))
        results = tuple(stored.get(order, ()))
        return SimpleNamespace(state="results" if results else "empty", results=results)

    def close(order, *, store, evidence, disposition, **kwargs):
        assert store == ports.promotion_store
        assert is_dataclass(disposition) and type(disposition).__name__ == "CloseDisposition"
        assert disposition.kept == ()
        events.append(("close", order, tuple(evidence), disposition.kind, disposition.error))
        if (case == "close-refused" and order in ("one", "two") or
                case == "saved-revision-missing-sibling" and not retry):
            raise PolicyFault("close-refused")
        return {}

    lifecycle = {}

    def report(order, kind, **fields):
        lifecycle.setdefault(order, []).append(SimpleNamespace(kind=kind, **fields))

    ports.promotion = SimpleNamespace(record_result=record_result, stored_results=stored_results)
    ports.feature_policy = SimpleNamespace(
        close=close, order_state=Mock(side_effect=lambda order, *, store: (
            "closed" if case == "closed-order" and order == "one" else "open")),
        lifecycle_facts=lambda order, *, store: tuple(lifecycle.get(order, ())),
        report_join=lambda order, *, store, revision, set, at, actor: report(
            order, "join", revision=revision, set=set, at=at, actor=actor),
        report_zone_test=lambda order, *, store, revision, at, actor: report(
            order, "zone-test-pass", revision=revision, outcome="passed", at=at, actor=actor),
        report_push_verified=lambda order, *, store, pushed, remote, at, actor: report(
            order, "push-verified", pushed=pushed, remote=remote, at=at, actor=actor))
    ports.error = Mock()
    ports.here = Path("/tool/bin")
    ports.files.ensure_folder("/tool/zone")
    ports.files.write_text("/tool/zone/zone.mk", "")
    ports.find_tool = lambda _: ("ccting", [])
    finding = {"kind": "security", "where": "app/file.py:7", "severity": 2, "text": "finding-token"}
    ports.zone_tool = lambda: type("Tool", (), {"review_findings": lambda self, tree: (
        [finding] if case == "findings-held" and Path(tree).name == "one" else [])})()
    held = team.dir / "security-held/app.jsonl"
    if case == "findings-held":
        ports.files.ensure_folder(held.parent)
        ports.files.write_text(held, json.dumps(finding) + "\n")
    ting_calls = []
    ports.proc.programs["ccting"] = lambda inv: (ting_calls.append(inv.argv) or 0, Result(0))
    ports.proc.programs["make"] = lambda _: (0, Result(0))
    ports.proc.programs["lsof"] = (Mock(side_effect=ProcessError("lookup failed")) if case == "agent-lookup-error"
                                   else lambda _: (0, Result(0)))
    def git_command(inv):
        if "status" in inv.argv:
            status = git.status(str(inv.cwd))
            return 0, Result(0, b"".join(f"{code} {name}\0".encode() for name, code in status.items()))
        return 0, Result(0, str(inv.cwd).encode())

    ports.proc.programs["git"] = git_command
    if case.startswith("agent-"):
        tree = team.root / "wo/app" / case
        workspace = f"rwt-{case}"
        head = git.commit_tree(repo, git.write_tree(repo), (), "unrelated") if case == "agent-unique" else base
        ports.files.ensure_folder(tree)
        ports.files.write_text(tree / ".git", "worktree")
        git.add_worktree(repo, str(tree), head, branch=f"req/app/{workspace}")
        if case != "agent-unrecorded":
            team.save_wo({"wo": case, "zone": "app", "tree": str(tree), "workspace": workspace})
        if case == "agent-dirty":
            git.working(str(tree)).files["unsaved"] = b"work"
    records = [("one", "app", True), ("two", "app", True),
               ("waiting", "app", False), ("other", "web", True)]
    if case == "uncontained":
        records.append(("unique", "app", True))
    for wo, zone, joined in records:
        tree = team.root / "wo" / zone / wo
        ports.files.ensure_folder(tree)
        ports.files.write_text(tree / ".git", "worktree")
        ports.files.ensure_folder(tree / "cargo-target")
        ports.files.write_text(tree / "cargo-target/output", "output")
        ports.files.write_text(tree / ".test-record-one", "result")
        rec = {"wo": wo, "zone": zone, "workspace": wo, "tree": str(tree)}
        if joined:
            rec["joined"] = "joined"
            rec["join_receipt"] = {"revision": commit, "set": None,
                                   "at": "2025-01-01T00:00:00Z", "actor": "join-performer"}
            tip = (git.commit_tree(repo, git.write_tree(repo), (), "unique") if wo == "unique"
                   else request_tip if case in ("replayed", "unmatched") and wo == "one" else base)
            git.update_ref(repo, f"refs/heads/req/{zone}/{wo}", tip)
            if wo == "unique":
                unique_tip = tip
        if case == "findings-held" and wo == "one":
            rec["findings_held"] = [["app/file.py:7", "finding-token"]]
        team.save_wo(rec)

    def remove(repo_arg, workspace):
        events.append(("remove", workspace))
        if case == "remove-fails" and workspace == "one":
            raise JjError("cannot remove one")
        folder = team.root / "wo" / "app" / workspace.removeprefix("rwt-")
        if workspace.startswith("rwt-agent-"):
            git.remove_worktree(repo, str(folder), force=1)
        ports.files.remove_tree(folder)

    ports.history.remove_folder = Mock(side_effect=remove)
    read_remote = git.remote_refs
    push_ref = git.push_ref
    reads = 0
    retry = False

    def observe_push(*args, **kwargs):
        events.append(("push",))
        return push_ref(*args, **kwargs)

    git.push_ref = observe_push

    def observe_remote(*args, **kwargs):
        nonlocal reads
        reads += 1
        if reads > 1 and not retry:
            assert all(ports.files.exists(team.wo_file(wo)) for wo, _, _ in records)
            if case.startswith("agent-") and case != "agent-unrecorded":
                assert ports.files.exists(team.wo_file(case))
            ports.history.remove_folder.assert_not_called()
        answer = read_remote(*args, **kwargs)
        if answer.get("refs/heads/zone/2.x/app") == commit and not retry:
            ports.env["CODETEAM_SESSION"] = "push-performer"
            monkeypatch.setattr(ports.clock, "now", lambda: 1735862400.0)
        events.append(("remote-read", answer.copy()))
        return answer

    git.remote_refs = observe_remote
    if case == "unset":
        team.m["land"].pop("zone_remote")
    elif case == "unknown-remote":
        team.m["land"]["zone_remote"] = "/missing"
    elif case == "mismatch":
        read = git.remote_refs
        calls = 0

        def remote_refs(*args, **kwargs):
            nonlocal calls
            calls += 1
            return read(*args, **kwargs) if calls == 1 else {"refs/heads/zone/2.x/app": "wrong"}

        git.remote_refs = remote_refs
    elif case not in ("landed", "uncontained", "unmatched", "replayed", "findings-held", "remove-fails",
                       "missing-receipt", "stale-receipt", "close-refused", "closed-order",
                       "ordinary-checkpoint-no-store", "saved-revision-missing-sibling") and not case.startswith("agent-"):
        git.push_ref = Mock(side_effect=GitError(case))
    refused_evidence = case in ("missing-receipt", "stale-receipt", "close-refused", "saved-revision-missing-sibling")
    landed = case in ("landed", "uncontained", "unmatched", "replayed", "findings-held", "remove-fails", "unset", "closed-order") or case.startswith("agent-")
    if case in ("missing-receipt", "stale-receipt"):
        with pytest.raises(SystemExit) as refusal:
            land_zone(ports, team, "app", commit)
        assert refusal.value.code == 3
        assert refusal.value.rule == "proof-unavailable"
        assert not any(event[0] in ("push", "remove", "close", "record") for event in events)
        assert lifecycle == {}
        ports.history.remove_folder.assert_not_called()
        return
    outcome = land_zone(ports, team, "app", commit)
    if case == "ordinary-checkpoint-no-store":
        assert outcome == 0
        assert sum(event[0] == "push" for event in events) == 1
        assert any(event[0] == "remote-read" and event[1].get("refs/heads/zone/2.x/app") == commit
                   for event in events)
        assert not any(event[0] in ("record", "read", "close", "remove") for event in events)
        assert lifecycle == {}
        ports.feature_policy.order_state.assert_not_called()
        ports.history.remove_folder.assert_not_called()
        for wo in ("one", "two"):
            assert ports.files.exists(team.wo_file(wo))
            assert ports.files.exists(team.root / "wo/app" / wo)
        return
    if not refused_evidence:
        assert outcome == (0 if landed else 7)
    removed = {"two"} if case in ("remove-fails", "unmatched", "closed-order") else {"one", "two"} if landed and case != "unset" else set()
    if case.startswith("agent-"):
        live = team.wo_file(case)
        retired = live.with_suffix(".retired.json")
        removed_agent = case == "agent-clean"
        assert ports.files.exists(team.root / "wo/app" / case) == (not removed_agent)
        assert ports.files.exists(live) == (not removed_agent and case != "agent-unrecorded")
        assert not ports.files.exists(retired)
        assert any(call.args[1] == f"rwt-{case}" for call in ports.history.remove_folder.call_args_list) == removed_agent
        if case == "agent-lookup-error":
            assert any(line.startswith(f"kept agent copy {case}:") and "live processes not checked" in line
                       for line in capsys.readouterr().err.splitlines())
    for wo, zone, _ in records:
        live = team.wo_file(wo)
        retired = live.with_suffix(".retired.json")
        tree = team.root / "wo" / zone / wo
        assert ports.files.exists(live) == (wo not in removed)
        refused_after_removal = case in ("close-refused", "saved-revision-missing-sibling") and any(
            event[:2] == ("close", wo) for event in events)
        assert ports.files.exists(tree) == (wo not in removed and not refused_after_removal)
        assert not ports.files.exists(retired)
        if wo in removed:
            assert not any(call[1] == "uninit" and str(tree) in call for call in ting_calls)
    if removed:
        rows = [json.loads(line) for line in ports.files.read_text(team.dir / "landed.log").splitlines()]
        assert not any(row.get("landed") in (case, "unique") for row in rows)
        rows = [row for row in rows if row.get("landed") in ("one", "two")]
        assert len(rows) == len(removed)
        assert {row["landed"] for row in rows} == removed
        for row in rows:
            assert (row["zone"], row["commit"], row["ref"], row["sha"]) == (
                "app", commit, "refs/heads/zone/2.x/app", commit)
    if refused_evidence:
        rows = (ports.files.read_text(team.dir / "landed.log").splitlines()
                if ports.files.exists(team.dir / "landed.log") else [])
        assert not any(json.loads(line).get("landed") in ("one", "two") for line in rows)
        if case in ("missing-receipt", "stale-receipt"):
            assert not any(event[0] == "close" or (event[0] == "record" and event[2].name == "zone-test")
                           for event in events)
        else:
            assert any(event[0] == "close" for event in events)
    for order in removed | ({event[1] for event in events if event[0] == "close"}
                            if case in ("close-refused", "saved-revision-missing-sibling") else set()):
        records_for_order = [(i, event[2]) for i, event in enumerate(events)
                             if event[0] == "record" and event[1] == order]
        tests = [(i, result) for i, result in records_for_order if result.name == "zone-test"]
        pushes = [(i, result) for i, result in records_for_order if result.name == "push-verified"]
        assert len(tests) == len(pushes) == 1
        test_index, test_result = tests[0]
        push_index, push_result = pushes[0]
        assert (test_result.outcome, test_result.revision, test_result.scope, test_result.evidence) == (
            "pass", commit, "app", (receipt,))
        assert (test_result.at, test_result.actor) == ("2025-01-02T00:00:00Z", "test-performer")
        facts = lifecycle[order]
        assert [(fact.kind, fact.at, fact.actor) for fact in facts] == [
            ("join", "2025-01-01T00:00:00Z", "join-performer"),
            ("zone-test-pass", test_result.at, test_result.actor),
            ("push-verified", "2025-01-03T00:00:00Z", "push-performer")]
        assert (facts[2].pushed, facts[2].remote) == (commit, commit)
        assert (push_result.outcome, push_result.revision, push_result.scope) == ("pass", commit, "app")
        assert "refs/heads/zone/2.x/app" in " ".join(push_result.evidence)
        assert commit in " ".join(push_result.evidence)
        push_call = next(i for i, event in enumerate(events) if event[0] == "push")
        verified = next(i for i, event in enumerate(events) if event[0] == "remote-read"
                        and event[1].get("refs/heads/zone/2.x/app") == commit)
        pre_read = next(i for i, event in enumerate(events) if event == ("read", order) and verified < i < push_index)
        read = next(i for i, event in enumerate(events) if event == ("read", order) and i > push_index)
        close_index = next(i for i, event in enumerate(events) if event[0] == "close" and event[1] == order)
        assert test_index < push_call < verified < pre_read < push_index < read < close_index
        assert set(events[close_index][2]) == {test_result.id, push_result.id}
        removal = next(i for i, event in enumerate(events) if event == ("remove", order))
        assert read < removal < close_index
        assert events[close_index][3:] == ("removed", "")
    if case == "saved-revision-missing-sibling":
        assert {event[1] for event in events if event[0] == "close"} == {"one", "two"}
        saved_two = team.wo("two")["verified_close"]
        assert saved_two["kind"] == "removed"
        assert saved_two["ids"] == [result.id for result in stored["two"]]
        damaged = team.wo("one")
        del damaged["verified_close"]["revision"]
        team.save_wo(damaged)
        events.clear()
        ports.history.remove_folder.reset_mock()
        capsys.readouterr()
        retry = True
        with pytest.raises(SystemExit) as refusal:
            land_zone(ports, team, "app", commit)
        assert refusal.value.code == 3
        assert refusal.value.rule == "proof-unavailable"
        output = capsys.readouterr()
        diagnostic = output.out + output.err + str(refusal.value)
        assert "one" in diagnostic and "revision" in diagnostic
        assert not any(event[0] in ("push", "remove", "record") for event in events)
        ports.history.remove_folder.assert_not_called()
        assert [event for event in events if event[0] == "close"] == [
            ("close", "two", tuple(saved_two["ids"]), "removed", "")]
        assert team.wo("one") == damaged
        assert not ports.files.exists(team.wo_file("two"))
        assert not ports.files.exists(team.root / "wo/app/two")
        assert len(stored["one"]) == len(stored["two"]) == 2
        return
    if case == "close-refused":
        error = capsys.readouterr().err
        refused = [event[1] for event in events if event[0] == "close"]
        assert refused and "close-refused" in error
        for order in refused:
            assert order in error
            assert ports.files.exists(team.wo_file(order))
            branch = f"refs/heads/req/app/{order}"
            assert git.refs(repo, (branch,)) == {branch: base}
        assert set(refused) == {"one", "two"}
        saved = {order: team.wo(order)["verified_close"] for order in refused}
        for order in refused:
            assert saved[order]["kind"] == "removed"
            assert saved[order]["ids"] == [result.id for result in stored[order]]
            assert team.wo(order)["push_readback"] == {
                "revision": commit, "ref": "refs/heads/zone/2.x/app", "sha": commit,
                "at": "2025-01-03T00:00:00Z", "actor": "push-performer"}
        newer = git.commit(repo, "new independent work", allow_empty=True)
        tree = team.root / "wo/app/three"
        ports.files.ensure_folder(tree)
        ports.files.write_text(tree / ".git", "worktree")
        team.save_wo({"wo": "three", "zone": "app", "workspace": "three", "tree": str(tree), "joined": "joined",
                      "join_receipt": {"revision": newer, "set": None, "at": "2025-01-01T00:00:00Z",
                                       "actor": "join-performer"}})
        git.update_ref(repo, "refs/heads/req/app/three", newer)
        team.log({"time": "now", "zit": "zone/app", "commit": newer, "result_ids": ["new-receipt"],
                  "passed": True, "exit": 0})
        events.clear()
        ports.history.remove_folder.reset_mock()
        retry = True
        assert land_zone(ports, team, "app", newer) == 0
        assert sum(event[0] == "push" for event in events) == 1
        assert any(event[0] == "remote-read" and event[1].get("refs/heads/zone/2.x/app") == newer
                   for event in events)
        assert [event for event in events if event[0] == "remove"] == [("remove", "three")]
        assert [event[1] for event in events if event[0] == "record"] == ["three", "three"]
        assert [(result.name, result.revision, result.evidence) for result in stored["three"][:1]] == [
            ("zone-test", newer, ("new-receipt",))]
        assert (stored["three"][1].name, stored["three"][1].revision) == ("push-verified", newer)
        for order in refused:
            assert team.wo(order)["verified_close"] == saved[order]
            assert len(stored[order]) == 2
        assert not ports.files.exists(team.wo_file("three"))
        assert not ports.files.exists(tree)
        rows = [json.loads(line) for line in ports.files.read_text(team.dir / "landed.log").splitlines()]
        landed_three = [row for row in rows if row.get("landed") == "three"]
        assert len(landed_three) == 1
        assert tuple(landed_three[0][key] for key in ("zone", "commit", "ref", "sha")) == (
            "app", newer, "refs/heads/zone/2.x/app", newer)
    if case == "remove-fails":
        failure_close = next(event for event in events if event[:2] == ("close", "one"))
        assert failure_close[3:] == ("clean-failed", "cannot remove one")
        assert events.index(("remove", "one")) < events.index(failure_close)
        assert ports.files.exists(team.root / "wo/app/one")
    if case == "closed-order":
        assert not any(event[0] in ("record", "close") and event[1] == "one" for event in events)
    if case == "replayed":
        assert not git.refs(repo, ("refs/heads/req/app/one",))
    if case == "unmatched":
        assert git.refs(repo, ("refs/heads/req/app/one",)) == {"refs/heads/req/app/one": request_tip}
        assert any(line.startswith("kept one:") and "req/app/one" in line
                   for line in capsys.readouterr().err.splitlines())
    if case == "uncontained":
        assert git.refs(repo, ("refs/heads/req/app/unique",)) == {"refs/heads/req/app/unique": unique_tip}
        assert all(call.args[1] != "unique" for call in ports.history.remove_folder.call_args_list)
    if case == "findings-held":
        assert ports.files.read_text(held) == json.dumps(finding) + "\n"
        assert not any("finding-token" in row[2] for row in team.notifications)
    if case == "unset":
        assert len(team.notifications) == 1
        assert team.notifications[0][0] == seat_recipient(team.m, "orc")
        assert land_zone(ports, team, "app", commit) == 0
        assert len(team.notifications) == 1
    elif not landed and not refused_evidence:
        assert any(row[0] == seat_recipient(team.m, "orc") for row in team.notifications)
        if case not in ("unknown-remote", "mismatch"):
            assert any(case in row[2] for row in team.notifications)
            assert any(row[0] == "creator" for row in team.notifications) == (case != "other git failure")
