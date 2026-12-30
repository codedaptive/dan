# codechi:test zit
import json
import os
from datetime import datetime
from pathlib import Path

import pytest

from dan.landing.cases.real_join_case import real_join_case
from dan.landing.features.close_child import close_child
from test_land_feature_close_support import advance_and_close, record_calls


@pytest.mark.parametrize("case", ["feature", "single", "withdrawn-producer", "late-dependency", "cleanup-failure",
                                  "readback-refused", "joined-revision-mismatch"])
def test_wo_cut_and_join(tmp_path, monkeypatch, request, capsys, case):
    options = {"native_receipts": True} if case in ("feature", "cleanup-failure", "readback-refused",
                                                     "joined-revision-mismatch") else {}
    setup = real_join_case(tmp_path, monkeypatch, request.addfinalizer, feature=True, **options)
    original_command, git, repo = setup.command, setup.git, setup.repo

    def command(*args):
        if args[0] not in ("join", "zit"):
            return original_command(*args)
        with monkeypatch.context() as context:
            context.setenv("CODETEAM_SESSION", "join-performer" if args[0] == "join" else "test-performer")
            context.setattr(setup.ports.clock, "now", lambda: 1735689600.0 if args[0] == "join" else 1735776000.0)
            return original_command(*args)

    setup.command = command
    if case == "single":
        assert not (setup.team.dir / "v55-features.json").exists()
        command("wo-cut", "app", "single", "--goal", "goal", "--done", "done")
        tree = setup.change("app", "single")
        command("join", "single")
        assert git(repo, "show", "zone/app:app/single.py") == "value = 'single'"
        assert tree.is_dir()
        assert not (setup.team.dir / "v55-features.json").exists()
        return

    binary_name = os.environ.get("CCWKO_FEATURE_BINARY")
    if not binary_name:
        pytest.skip("CCWKO_FEATURE_BINARY is not set")
    binary = Path(binary_name)
    if not binary.is_absolute():
        pytest.fail("CCWKO_FEATURE_BINARY must be an absolute path")
    if not binary.is_file():
        pytest.fail("CCWKO_FEATURE_BINARY does not name an available file")

    from dan.adapters.ccwko import Ccwko
    from dan.paths.ccwko_store import ccwko_store
    from dan.timefmt.stamp import Stamp, stamp

    local_bin = tmp_path / "home/.local/bin"
    local_bin.mkdir(parents=True, exist_ok=True)
    (local_bin / "ccwko").symlink_to(binary.resolve(strict=True))
    ports, team = setup.ports, setup.team
    store = Path(ports.promotion_store)
    assert store.is_relative_to(tmp_path) and store == ccwko_store(team.root)
    if case in ("feature", "cleanup-failure", "joined-revision-mismatch"):
        assert not store.exists()
        store.mkdir(parents=True)
    else:
        store.mkdir(parents=True, exist_ok=True)
    policy = ports.feature_policy
    assert isinstance(policy, Ccwko) and policy is ports.promotion
    assert Path(policy.binary).resolve(strict=True) == binary.resolve(strict=True)

    def seed_parent(parent):
        if policy.order(parent, store=store) is None:
            policy.cut(parent, store=store, group="app", goal="goal", done_when="done",
                       at=stamp(ports.clock.now(), Stamp.UTC), actor="test")

    if case == "readback-refused":
        from dan.model.policy_fault import PolicyFault

        command("wo-cut", "feature", "--goal", "goal", "--done", "done")
        seed_parent("feature")
        command("wo-cut", "a", "--parent", "feature", "--group", "app", "--goal", "goal", "--done", "done")
        tree = setup.change("app", "a")
        command("join", "a")
        revision = team.wo("a")["join_receipt"]["revision"]
        ref = "refs/heads/zone/2.x/app"
        hook = setup.remote / "hooks/post-receive"
        hook.write_text('#!/bin/sh\nwhile read old new ref; do\n'
                        '  printf "%s\\n" "$new" > "$PWD/readback-push"\n'
                        '  git update-ref -d "$ref"\ndone\n')
        hook.chmod(0o755)
        with monkeypatch.context() as observer:
            pushes = record_calls(observer, ports.git_history, "push_ref")
            removals = record_calls(observer, ports.history, "remove_folder")
            closes = record_calls(observer, policy, "close")
            with pytest.raises(SystemExit) as refusal:
                command("zit", "app")
        output = capsys.readouterr()
        assert refusal.value.code == 7
        assert "land app: not landed:" in output.out and "reads back nothing" in output.out
        assert len((tmp_path / "make-runs").read_text().splitlines()) == 1
        assert len(pushes) == 1 and pushes[0][0][2:4] == (ref, revision)
        assert (setup.remote / "readback-push").read_text().strip() == revision
        assert not git(repo, "ls-remote", str(setup.remote), ref)
        assert tree.is_dir() and not closes and not removals
        assert team.wo("a")["join_receipt"]["revision"] == revision
        assert "verified_close" not in team.wo("a")
        assert "push_readback" not in team.wo("a")
        assert policy.order_state("a", store=store) == "open"
        with pytest.raises(PolicyFault) as no_close:
            policy.close_evidence("a", store=store)
        assert no_close.value.outcome == "no-close"
        return

    if case == "cleanup-failure":
        command("wo-cut", "feature", "--goal", "goal", "--done", "done")
        seed_parent("feature")
        command("wo-cut", "a", "--parent", "feature", "--group", "app", "--goal", "goal", "--done", "done")
        a = setup.change("app", "a")
        command("wo-cut", "b", "--parent", "feature", "--group", "web", "--goal", "goal", "--done", "done")
        b = setup.change("web", "b")
        command("join", "a")
        (tmp_path / "fail-clean").write_text("fail cleanup\n")
        advance_and_close(setup, a, tmp_path=tmp_path, monkeypatch=monkeypatch, capsys=capsys, kind="clean-failed")
        assert a.is_dir()
        assert git(repo, "ls-remote", str(setup.remote), "refs/heads/zone/2.x/app").split()[0] == git(repo, "rev-parse", "zone/app")
        records = setup.team.dir / "v55-features.json"
        feature = json.loads(records.read_text())["feature"]
        child = next(child for child in feature["children"] if child["id"] == "a")
        assert child["state"] == "closed"
        assert child["cleanup_pending"] is True
        assert child["cleanup_debt"]["id"] == "a"
        assert child["cleanup_debt"]["group"] == "app"
        assert child["cleanup_debt"]["error"]
        assert child["close"] == {"clean_failed": child["cleanup_debt"]["error"]}
        assert feature["parent_ready"] is False

        before_refusal = records.read_bytes()
        with pytest.raises(SystemExit) as refused:
            command("add-dependency", "a", "--depends-on", "b", "--at", "2026-12-29T12:00:00Z", "--actor", "test")
        assert refused.value.code == 3
        assert refused.value.rule == "transition-not-allowed"
        assert records.read_bytes() == before_refusal

        closing_evidence = policy.close_evidence("a", store=store)
        assert policy.order_state("a", store=store) == "closed"
        assert any(debt.id == "a" and debt.group == "app" for debt in policy.cleanup_pending(store=store))
        (tmp_path / "fail-clean").unlink()
        with monkeypatch.context() as observer:
            observer.setenv("CODETEAM_SESSION", "cleanup-performer")
            observer.setattr(setup.ports.clock, "now", lambda: 1735948800.0)
            closes = record_calls(observer, policy, "close")
            resolved = record_calls(observer, policy, "cleanup_resolved")
            original_command("zit", "app")
            assert not closes
            assert resolved == [(("a",), {"store": ports.promotion_store, "at": "2025-01-04T00:00:00Z",
                                         "actor": "cleanup-performer"})]
        assert not any(debt.id == "a" for debt in policy.cleanup_pending(store=store))
        assert policy.order_state("a", store=store) == "closed"
        assert policy.close_evidence("a", store=store) == closing_evidence
        assert not a.exists()
        feature = json.loads(records.read_text())["feature"]
        child = next(child for child in feature["children"] if child["id"] == "a")
        assert child["state"] == "closed" and child["cleanup_pending"] is False
        assert child["cleanup_resolved"]["actor"] == "codeteam-land"
        assert datetime.fromisoformat(child["cleanup_resolved"]["at"]).timestamp() == 1735948800.0

        command("join", "b")
        git(repo, "push", str(setup.remote), "refs/heads/zone/web:refs/heads/zone/2.x/web")
        assert git(repo, "ls-remote", str(setup.remote), "refs/heads/zone/2.x/web").split()[0] == git(repo, "rev-parse", "zone/web")
        from dan.model.close_disposition import CloseDisposition

        close_child(setup.ports, setup.team, setup.team.wo("b"),
                    disposition=CloseDisposition("kept", kept=("kept-entry",)))
        feature = json.loads(records.read_text())["feature"]
        kept = next(child for child in feature["children"] if child["id"] == "b")
        assert b.is_dir() and kept["state"] == "closed"
        assert kept["close"] == {"kept": ["kept-entry"]}
        assert kept["cleanup_pending"] is False
        assert feature["parent_ready"] is True
        return

    if case in ("withdrawn-producer", "late-dependency"):
        command("wo-cut", "feature", "--goal", "goal", "--done", "done")
        seed_parent("feature")
        command("wo-cut", "a", "--parent", "feature", "--group", "app", "--goal", "goal", "--done", "done")
        setup.change("app", "a")
        dependency = ("--depends-on", "a") if case == "withdrawn-producer" else ()
        command("wo-cut", "b", "--parent", "feature", "--group", "web", *dependency,
                "--goal", "goal", "--done", "done")
        b = setup.change("web", "b")
        records = setup.team.dir / "v55-features.json"
        if case == "withdrawn-producer":
            command("wo-withdraw", "a", "--reason", "producer withdrawn")
            feature = json.loads(records.read_text())["feature"]
            children = {child["id"]: child for child in feature["children"]}
            assert set(children) == {"a", "b"}
            assert children["a"]["state"] == "withdrawn"
            assert children["b"]["dependencies"] == ["a"]
            assert children["b"]["unmet_dependencies"] == ["a"]
            assert feature["parent_ready"] is False
            command("wo-cut", "empty", "--goal", "goal", "--done", "done")
            seed_parent("empty")
            command("wo-cut", "only", "--parent", "empty", "--group", "db", "--goal", "goal", "--done", "done")
            command("wo-withdraw", "only", "--reason", "child withdrawn")
            empty = json.loads(records.read_text())["empty"]
            assert [child["state"] for child in empty["children"]] == ["withdrawn"]
            assert empty["parent_ready"] is False
            return

        before_refusal = records.read_bytes()
        for duplicate_id, token in (("A", "id-clash"), ("a", "record-exists")):
            with pytest.raises(SystemExit) as duplicate:
                command("wo-cut", duplicate_id, "--parent", "feature", "--group", "db",
                        "--goal", "goal", "--done", "done")
            assert duplicate.value.code == 3
            assert duplicate.value.rule == token
            assert records.read_bytes() == before_refusal
            assert not (tmp_path / "wo" / "db" / duplicate_id).exists()
        before = json.loads(records.read_text())["feature"]
        state = next(child["state"] for child in before["children"] if child["id"] == "b")
        evidence = (setup.team.dir / "checks/b.jsonl").read_bytes()
        tip, inode = git(b, "rev-parse", "HEAD"), b.stat().st_ino
        assert git(b, "ls-tree", "HEAD", "app/a.py") == ""
        for _ in range(2):
            assert command("add-dependency", "b", "--depends-on", "a", "--at", "2026-12-29T12:00:00Z",
                           "--actor", "test", "--evidence", "dependency-discovered") is None
            feature = json.loads(records.read_text())["feature"]
            consumer = next(child for child in feature["children"] if child["id"] == "b")
            assert consumer["dependencies"] == ["a"]
            assert consumer["unmet_dependencies"] == ["a"]
            assert consumer["state"] == state
            assert (setup.team.dir / "checks/b.jsonl").read_bytes() == evidence
            assert b.stat().st_ino == inode and git(b, "rev-parse", "HEAD") == tip
            assert git(b, "ls-tree", "HEAD", "app/a.py") == ""

        command("wo-cut", "other", "--goal", "goal", "--done", "done")
        seed_parent("other")
        command("wo-cut", "outsider", "--parent", "other", "--group", "docs", "--goal", "goal", "--done", "done")
        command("wo-cut", "c", "--parent", "feature", "--group", "db", "--goal", "goal", "--done", "done")
        for child, producer, at, actor, token, exit_code in (
            ("b", "outsider", "2026-12-29T12:00:00Z", "test", "bad-dependency", 3),
            ("a", "b", "2026-12-29T12:00:00Z", "test", "bad-dependency", 3),
            ("absent", "a", "2026-12-29T12:00:00Z", "test", "not-found", 4),
            ("bad/id", "a", "2026-12-29T12:00:00Z", "test", "bad-id", 3),
            ("b", "bad/id", "2026-12-29T12:00:00Z", "test", "bad-id", 3),
            ("b", "a", "not-a-time", "test", "bad-time", 3),
            ("b", "a", "2026-12-29T12:00:00Z", " ", "evidence-missing", 3),
        ):
            before_refusal = records.read_bytes()
            for _ in range(2):
                with pytest.raises(SystemExit) as refused:
                    command("add-dependency", child, "--depends-on", producer, "--at", at, "--actor", actor)
                assert refused.value.code == exit_code
                if exit_code == 4:
                    assert refused.value.error == token
                    assert getattr(refused.value, "rule", None) is None
                else:
                    assert refused.value.rule == token
                assert records.read_bytes() == before_refusal
        command("wo-withdraw", "a", "--reason", "producer withdrawn")
        before_refusal = records.read_bytes()
        for _ in range(2):
            with pytest.raises(SystemExit) as refused:
                command("add-dependency", "a", "--depends-on", "c",
                        "--at", "2026-12-29T12:00:00Z", "--actor", "test")
            assert refused.value.code == 3
            assert refused.value.rule == "transition-not-allowed"
            assert records.read_bytes() == before_refusal
        return

    command("wo-cut", "feature", "--goal", "goal", "--done", "done")
    assert not (tmp_path / "wo" / "app" / "feature").exists()
    seed_parent("feature")
    command("wo-cut", "a", "--parent", "feature", "--group", "app", "--goal", "goal", "--done", "done")
    a = setup.change("app", "a")
    command("wo-cut", "b", "--parent", "feature", "--group", "web", "--depends-on", "a", "--goal", "goal", "--done", "done")
    b = setup.change("web", "b")
    if case == "joined-revision-mismatch":
        command("join", "a")
        advance_and_close(setup, a, tmp_path=tmp_path, monkeypatch=monkeypatch, capsys=capsys, kind="reporting")
        return
    assert git(b, "show", "HEAD:app/a.py") == "value = 'a'"
    command("wo-cut", "d", "--parent", "feature", "--group", "worker", "--depends-on", "b", "--goal", "goal", "--done", "done")
    d = setup.change("worker", "d")
    assert git(d, "show", "HEAD:web/b.py") == "value = 'b'"
    before = git(repo, "rev-parse", "zone/worker")
    feature = json.loads((setup.team.dir / "v55-features.json").read_text())["feature"]
    children = {child["id"]: child for child in feature["children"]}
    assert children["b"]["state"] == "cut"
    assert children["d"]["unmet_dependencies"] == ["b"]
    with pytest.raises(SystemExit) as refused:
        command("join", "d")
    assert refused.value.code == 3
    assert git(repo, "rev-parse", "zone/worker") == before
    feature_after = json.loads((setup.team.dir / "v55-features.json").read_text())["feature"]
    assert next(child for child in feature_after["children"] if child["id"] == "b")["state"] == "cut"
    assert d.is_dir()

    command("join", "a")
    assert git(repo, "show", "zone/app:app/a.py") == "value = 'a'"
    assert a.is_dir()
    command("wo-cut", "app", "same-zone", "--goal", "goal", "--done", "done")
    assert (tmp_path / "wo" / "app" / "same-zone").is_dir()
    command("wo-cut", "c", "--parent", "feature", "--group", "db", "--goal", "goal", "--done", "done")
    c = setup.change("db", "c")
    command("wo-cut", "docs", "docs-change", "--goal", "goal", "--done", "done")
    docs = setup.change("docs", "docs-change")
    assert c.is_dir() and docs.is_dir() and b.is_dir() and d.is_dir()

    feature = json.loads((setup.team.dir / "v55-features.json").read_text())["feature"]
    assert feature["parent"] == "feature"
    children = {child["id"]: child for child in feature["children"]}
    assert set(children) == {"a", "b", "c", "d"}
    assert children["a"]["dependencies"] == []
    assert children["b"]["dependencies"] == ["a"]
    assert children["c"]["dependencies"] == []
    assert children["d"]["dependencies"] == ["b"]
    assert children["d"]["unmet_dependencies"] == ["b"]
    assert feature["parent_ready"] is False

    checks = {wo: setup.team.dir / "checks" / f"{wo}.jsonl" for wo in ("a", "b", "d")}
    before_checks = {wo: path.read_text() for wo, path in checks.items()}
    command("join", "c")
    command("zit", "db")
    command("join", "docs-change")
    command("zit", "docs")
    assert all(not line.startswith(("app/", "web/", "worker/")) and line not in ("app", "web", "worker")
               for line in (tmp_path / "make-runs").read_text().splitlines())
    assert {wo: path.read_text() for wo, path in checks.items()} == before_checks
    assert a.is_dir() and b.is_dir() and d.is_dir()
    assert not c.exists() and not docs.exists()
    for zone in ("db", "docs"):
        ref = f"refs/heads/zone/2.x/{zone}"
        assert git(repo, "ls-remote", str(setup.remote), ref).split()[0] == git(repo, "rev-parse", f"zone/{zone}")

    advance_and_close(setup, a, tmp_path=tmp_path, monkeypatch=monkeypatch, capsys=capsys, kind="removed")
    assert not a.exists()

    command("squash", "app")
    feature = json.loads((setup.team.dir / "v55-features.json").read_text())["feature"]
    child_a = next(child for child in feature["children"] if child["id"] == "a")
    change_a, commit_a = child_a["change_id"], child_a["squash"]
    command("approve", change_a, commit_a)
    before_integration = git(repo, "for-each-ref", "--format=%(objectname)", "refs/heads/integration")
    with pytest.raises(SystemExit) as waiting:
        command("land-change", change_a)
    assert waiting.value.code == 5
    integration = git(repo, "for-each-ref", "--format=%(objectname)", "refs/heads/integration")
    assert integration == before_integration or not before_integration and integration == git(repo, "rev-parse", "main")
    assert not (setup.team.dir / "v55-landing.json").exists()
    assert json.loads((setup.team.dir / "v55-features.json").read_text())["feature"]["parent_ready"] is False

    same_zone = setup.change("app", "same-zone")
    command("join", "same-zone")
    assert same_zone.is_dir()
    assert git(repo, "show", "zone/app:app/same-zone.py") == "value = 'same-zone'"
    assert checks["b"].read_text() == before_checks["b"]
    assert git(b, "ls-tree", "HEAD", "app/same-zone.py") == ""

    changes = {"app": change_a}
    for zone, wo, tree in (("web", "b", b), ("worker", "d", d)):
        runs_before_join = (tmp_path / "make-runs").read_text()
        command("join", wo)
        assert (tmp_path / "make-runs").read_text() == runs_before_join
        assert tree.is_dir()
        if wo == "b":
            proof = json.loads(checks["b"].read_text().splitlines()[-1])
            assert proof["exit"] == 0
            assert git(repo, "show", f"{proof['commit']}:app/a.py") == "value = 'a'"
            assert git(repo, "ls-tree", proof["tree"], "app/same-zone.py") == ""
            assert git(repo, "show", "zone/web:web/b.py") == "value = 'b'"
            assert git(repo, "ls-tree", "zone/web", "app/a.py", "app/same-zone.py") == ""
        command("zit", zone)
        ref = f"refs/heads/zone/2.x/{zone}"
        assert git(repo, "ls-remote", str(setup.remote), ref).split()[0] == git(repo, "rev-parse", f"zone/{zone}")
        assert not tree.exists()
        command("squash", zone)
        feature = json.loads((setup.team.dir / "v55-features.json").read_text())["feature"]
        child = next(child for child in feature["children"] if child["id"] == wo)
        change, commit = child["change_id"], child["squash"]
        command("approve", change, commit)
        changes[zone] = change
        if zone == "web":
            assert json.loads((setup.team.dir / "v55-features.json").read_text())["feature"]["parent_ready"] is False
            assert d.is_dir()

    command("squash", "db")
    feature = json.loads((setup.team.dir / "v55-features.json").read_text())["feature"]
    child_c = next(child for child in feature["children"] if child["id"] == "c")
    change_c, commit_c = child_c["change_id"], child_c["squash"]
    command("approve", change_c, commit_c)
    changes["db"] = change_c
    feature = json.loads((setup.team.dir / "v55-features.json").read_text())["feature"]
    assert feature["parent_ready"] is True
    assert all(child["state"] == "closed" and not child["unmet_dependencies"] for child in feature["children"])

    command("land-change", "--all")
    landing = json.loads((setup.team.dir / "v55-landing.json").read_text())
    batch = landing["batch"]
    assert {member["change_id"] for member in batch} == set(changes.values())
    order = [member["change_id"] for member in batch]
    assert order.index(changes["app"]) < order.index(changes["web"]) < order.index(changes["worker"])
