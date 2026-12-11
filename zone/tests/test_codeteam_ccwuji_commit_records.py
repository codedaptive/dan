"""Commit-record outcomes of squash, rework and withdraw with ccwuji, with every command faked."""

import builtins
import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

import codeteam_jj as layer


def _receipt_conflict(ccwuji_case, monkeypatch, mixed, commit, failure=None):
    repo, calls, answers, run = ccwuji_case
    folder = repo / "zone"
    (folder / "validation/jin/t").mkdir(parents=True)
    (folder / ".jin").mkdir()
    (folder / ".jin/state").write_bytes(b"zone state\n")
    files = ["validation/jin/t/A.json", "validation/jin/t/B.json", ".jin/state"]
    if mixed:
        files.append("a/file")
    squash = ("squash", "a", "--message=review a", "--json", "--actor", "codeteam-land")
    conflict = {"verb": "squash", "ok": False, "outcome": "conflict", "files": files,
                "lines": ["conflict: " + ", ".join(files), "nothing was written and no ref moved"]}
    answers[squash] = (1, json.dumps(conflict))
    refresh = ("folder", "refresh", str(folder), "--json", "--actor", "codeteam-land")
    dirs = ("validation/jin/t",) if failure == "tree-partial" else ("validation/jin/t", ".jin")
    widen = ("folder", "widen", str(folder), *dirs, "--json", "--actor", "codeteam-land")
    narrow = ("folder", "narrow", str(folder), "--json", "--actor", "codeteam-land")
    commit_files = ("commit-files", *files, "--message=receipts as main holds them", "--json", "--actor", "codeteam-land")
    answers[refresh] = (0, json.dumps({"ok": True, "outcome": "refreshed"}))
    answers[widen] = (0, json.dumps({"ok": True, "outcome": "widened"}))
    answers[("folder", "widen", str(folder), "validation/jin/t", ".jin", "--json", "--actor", "codeteam-land")] = (
        0, json.dumps({"ok": True, "outcome": "widened"}))
    answers[narrow] = (0, json.dumps({"ok": True, "outcome": "narrowed"}))
    answers[commit_files] = (0, json.dumps({"ok": True, "outcome": "committed", "commit": "receiptcommit"}))
    tree = ("ls-tree", "-d", "--name-only", "HEAD", "--", "validation/jin/t", ".jin")
    answers[tree] = (0, {"tree-partial": "validation/jin/t\n", "tree-none": ""}.get(failure, "validation/jin/t\n.jin\n"))
    if failure == "tree-error":
        answers[tree] = (1, "")
    if failure == "tree-none":
        (folder / "validation/jin/t/B.json").write_bytes(b"zone B\n")
    for step, command in (("refresh", refresh), ("widen", widen), ("commit", commit_files), ("narrow", narrow)):
        if failure and step in failure.split("+"):
            answers[command] = (1, json.dumps({"ok": False, "outcome": "refused", "lines": [f"{step} blocked"]}))
    if failure == "take":
        original_open = builtins.open
        def fail_take(path, mode="r", *args, **kwargs):
            if str(path) == str(folder / "validation/jin/t/A.json") and mode == "wb":
                raise OSError("take blocked")
            return original_open(path, mode, *args, **kwargs)
        monkeypatch.setattr(builtins, "open", fail_take)
    shows = []

    def show(argv, **kwargs):
        shows.append(argv)
        value = {"main:validation/jin/t/A.json": b"main A\n", "main:.jin/state": b"main state\n"}.get(argv[-1])
        return SimpleNamespace(returncode=0 if value is not None else 1, stdout=value or b"", stderr=b"")

    monkeypatch.setattr(layer, "subprocess", SimpleNamespace(run=show, DEVNULL=subprocess.DEVNULL))
    count = 0

    def sequenced(argv, **kwargs):
        nonlocal count
        if tuple(argv[1:]) == squash:
            count += 1
            if count == 2:
                answers[squash] = (0, json.dumps({"verb": "squash", "ok": True, "outcome": "squashed",
                                                   "change_id": "change", "commit": commit, "lines": []}))
        if argv[1:3] == ["folder", "widen"]:
            (folder / "validation/jin/t/B.json").write_bytes(b"zone B\n")
        if tuple(argv[1:]) == commit_files:
            assert (folder / "validation/jin/t/A.json").read_bytes() == b"main A\n"
            assert not (folder / "validation/jin/t/B.json").exists()
            assert (folder / ".jin/state").read_bytes() == b"main state\n"
        return run(argv, **kwargs)

    return sequenced, refresh, widen, commit_files, narrow, shows


def _paused_case(ccwuji_case, monkeypatch, args, scenario, commit):
    repo, calls, answers, run = ccwuji_case
    folder = repo / "paused-zone"
    folder.mkdir()
    files = ["validation/jin/t/A.json", ".jin/state"]
    if scenario == "paused-mixed":
        files.append("a/file")
    refusal = {"verb": "squash", "ok": False, "outcome": "zone-paused", "paused_folder": str(folder),
               "lines": [f"zone a is paused in {folder}: after-publish left its replay onto origin conflicted",
                         "nothing was squashed"]}
    answers[args] = (3, json.dumps(refusal))
    answers[("status", "--json")] = (0, json.dumps({"verb": "status", "ok": True, "outcome": "paused",
                                                      "paused": {"commit": "pending", "onto": "origin-oid", "files": files}}))
    resolve = ("resolve", "--json", "--actor", "codeteam-land")
    shows = []

    def show(argv, **kwargs):
        shows.append(argv)
        return SimpleNamespace(returncode=0, stdout=b"origin receipt\n", stderr=b"")

    monkeypatch.setattr(layer, "subprocess", SimpleNamespace(run=show, DEVNULL=subprocess.DEVNULL))
    count = 0
    def sequenced(argv, **kwargs):
        nonlocal count
        if tuple(argv[1:]) == resolve:
            count += 1
            if scenario == "paused-failed":
                answers[resolve] = (1, json.dumps({"verb": "resolve", "ok": False, "outcome": "conflicted", "files": ["a/file"]}))
            elif count == 1:
                answers[resolve] = (1, json.dumps({"verb": "resolve", "ok": False, "outcome": "files-written", "files": files}))
            else:
                assert all((folder / path).read_bytes() == b"origin receipt\n" for path in files)
                answers[resolve] = (0, json.dumps({"verb": "resolve", "ok": True, "outcome": "moved"}))
                answers[args] = (0, json.dumps({"verb": "squash", "ok": True, "outcome": "squashed",
                                                "change_id": "change", "commit": commit}))
        return run(argv, **kwargs)
    return sequenced, refusal, folder, files, shows


@pytest.mark.parametrize("code,answer,error,message,scenario", [
    pytest.param(0, {"verb": "squash", "ok": True, "outcome": "squashed", "lines": [], "change_id": "change",
                     "commit": "commit"}, None, "review a", "ordinary", id="squashed"),
    pytest.param(3, {"verb": "squash", "ok": False, "outcome": "refused", "lines": [], "change_id": "change",
                     "commit": "commit"}, "squash refused", "review a", "ordinary", id="refused"),
    pytest.param(0, {"verb": "squash", "ok": True, "outcome": "nothing-to-squash", "zone": "a", "source": "zone/a"},
                 "zone zone/a has nothing to squash", "review a", "ordinary", id="nothing-to-squash"),
    pytest.param(1, None, None, "review a", "receipts", id="receipt-conflict"),
    pytest.param(3, None, None, "review a", "paused", id="paused-receipts"),
    pytest.param(3, None, None, "review a", "paused-mixed", id="paused-mixed"),
    pytest.param(3, None, None, "review a", "paused-failed", id="paused-settle-failed"),
    pytest.param(3, None, None, "review a", "paused-fields-missing", id="paused-fields-missing"),
    pytest.param(1, None, "a/file", "review a", "mixed", id="mixed-conflict"),
    pytest.param(1, {"verb": "squash", "ok": False, "outcome": "conflict",
                     "files": ["pkg/validation/jin/x", "pkg/.jin/y"],
                     "lines": ["conflict", "nothing was written and no ref moved"]},
                 "conflict", "review a", "nested", id="nested-jin-conflict"),
    pytest.param(1, None, "ccwuji folder refused: refresh blocked", "review a", "refresh", id="settle-refresh"),
    pytest.param(1, None, "ccwuji folder refused: widen blocked", "review a", "widen", id="settle-widen"),
    pytest.param(1, None, "take blocked", "review a", "take", id="settle-take"),
    pytest.param(1, None, "ccwuji commit-files refused: commit blocked", "review a", "commit", id="settle-commit"),
    pytest.param(1, None, "ccwuji folder refused: narrow blocked", "review a", "narrow", id="settle-narrow"),
    pytest.param(1, None, "ccwuji commit-files refused: commit blocked", "review a", "commit+narrow", id="settle-commit-and-narrow"),
    pytest.param(1, None, None, "review a", "tree-partial", id="tree-partial"),
    pytest.param(1, None, None, "review a", "tree-none", id="tree-none"),
    pytest.param(1, None, "git ls-tree -d exited 1: ", "review a", "tree-error", id="tree-error"),
    pytest.param(1, None, None, "review a", "large", id="settle-large-batched"),
    pytest.param(1, None, None, "review a", "large-refusal", id="settle-second-widen-refused"),
])
def test_squash(ccwuji_case, monkeypatch, code, answer, error, message, scenario):
    repo, calls, answers, run = ccwuji_case
    args = ("squash", "a", f"--message={message}", "--json", "--actor", "codeteam-land")
    if scenario.startswith("paused"):
        run, refusal, folder, files, shows = _paused_case(ccwuji_case, monkeypatch, args, scenario, "commit")
        if scenario == "paused-fields-missing":
            answers[("status", "--json")] = (0, json.dumps({"verb": "status", "ok": True, "outcome": "paused",
                                                           "paused": {"commit": "c1"}}))
        result = failure = None
        try:
            result = layer.squash(repo, repo / "zone", "main", "zone/a", message, run=run)
        except (layer.JjError, KeyError) as caught:
            failure = caught
        prefix = f"ccwuji squash zone-paused: {refusal['lines'][0]}; nothing was squashed"
        if scenario == "paused":
            assert failure is None, str(failure)
            assert result == layer.Squash("change", "commit", False)
            assert (repo / ".git/codeteam-squash-zone%2Fa").read_text() == "change\n"
            assert (repo / ".git/codeteam-commit-zone%2Fa").read_text() == "change commit\n"
            assert shows == [["git", "-C", str(repo), "show", f"origin-oid:{path}"] for path in files]
        else:
            assert isinstance(failure, layer.JjError)
            suffix = ("conflicted files: validation/jin/t/A.json, .jin/state, a/file" if scenario == "paused-mixed"
                      else f"ccwuji status in {folder} named no paused files" if scenario == "paused-fields-missing"
                      else f"the receipts were not settled: ccwuji resolve left the zone paused in {folder}")
            assert str(failure) == f"{prefix}; {suffix}"
            assert failure.answer == refusal
            assert not (repo / ".git/codeteam-squash-zone%2Fa").exists()
            assert not (repo / ".git/codeteam-commit-zone%2Fa").exists()
        binary = layer.CCWUJI
        expected = [([binary, *args], repo), ([binary, "status", "--json"], folder)]
        resolve = ([binary, "resolve", "--json", "--actor", "codeteam-land"], folder)
        if scenario == "paused":
            expected += [resolve, resolve, ([binary, *args], repo)]
        elif scenario == "paused-failed":
            expected += [resolve]
        assert calls == expected
        return
    if scenario in ("large", "large-refusal"):
        folder = repo / "zone"
        folder.mkdir()
        dirs = [f"validation/jin/{i:04d}-" + "x" * 50 for i in range(3000)]
        files = [f"{d}/receipt" for d in dirs]
        conflict = {"verb": "squash", "ok": False, "outcome": "conflict", "files": files, "lines": ["conflict"]}
        batches, events = [], []
        monkeypatch.setattr(layer, "subprocess", SimpleNamespace(
            run=lambda *a, **kw: SimpleNamespace(returncode=1, stdout=b"", stderr=b""), DEVNULL=subprocess.DEVNULL))

        def run_large(argv, **kwargs):
            events.append(argv)
            if argv[1:6] == ["ls-tree", "-d", "--name-only", "HEAD", "--"]:
                return SimpleNamespace(returncode=0, stdout="\n".join(argv[6:]) + "\n", stderr="")
            if argv[1:2] == ["squash"]:
                first = sum(event[1:2] == ["squash"] for event in events) == 1
                response = conflict if first else {"verb": "squash", "ok": True, "outcome": "squashed",
                                                   "change_id": "change", "commit": "commit"}
            elif argv[1:3] == ["folder", "widen"]:
                assert argv[3] == str(folder) and argv[-3:] == ["--json", "--actor", "codeteam-land"]
                batches.append(argv[4:-3])
                refused = scenario == "large-refusal" and len(batches) == 2
                response = {"verb": "folder", "ok": not refused, "outcome": "refused" if refused else "widened",
                            "lines": ["widen blocked"] if refused else []}
            else:
                response = {"verb": argv[1], "ok": True, "outcome": "done", "commit": "receiptcommit"}
            return SimpleNamespace(returncode=0 if response["ok"] else 1, stdout=json.dumps(response), stderr="")

        failure = None
        try:
            result = layer.squash(repo, folder, "main", "zone/a", message, run=run_large)
        except layer.JjError as caught:
            failure = caught
        if scenario == "large-refusal":
            assert failure is not None
            assert "; the receipts were not settled: widen failed: ccwuji folder refused: widen blocked" in str(failure)
            assert len(batches) == 2
            assert [p for batch in batches for p in batch] == dirs[:sum(map(len, batches))]
            assert any(event[1:3] == ["folder", "narrow"] for event in events)
            assert sum(event[1:2] == ["squash"] for event in events) == 1
        else:
            assert failure is None
            assert result == layer.Squash("change", "commit", False)
            assert [p for batch in batches for p in batch] == dirs
            assert len(batches) > 1
        assert all(sum(len(p.encode("utf-8")) + 1 for p in batch) <= 65536 for batch in batches)
        return
    if scenario in ("ordinary", "nested"):
        answers[args] = (code, json.dumps(answer))
        if scenario == "nested":
            shows = []
            monkeypatch.setattr(layer, "subprocess", SimpleNamespace(
                run=lambda *args, **kwargs: shows.append(args), DEVNULL=subprocess.DEVNULL))
    else:
        run, refresh, widen, commit_files, narrow, shows = _receipt_conflict(
            ccwuji_case, monkeypatch, scenario == "mixed", "commit",
            None if scenario in ("receipts", "mixed") else scenario)
    if scenario not in ("ordinary", "nested", "receipts", "mixed", "tree-partial", "tree-none"):
        try:
            layer.squash(repo, repo / "zone", "main", "zone/a", message, run=run)
        except (layer.JjError, OSError) as caught:
            failure = caught
        else:
            pytest.fail("settle unexpectedly succeeded")
        assert isinstance(failure, layer.JjError)
        assert str(failure) == (
            "ccwuji squash conflict: conflict: validation/jin/t/A.json, validation/jin/t/B.json, .jin/state; "
            "nothing was written and no ref moved; the receipts were not settled: "
            f"{'widen' if scenario == 'tree-error' else scenario.split('+')[0]} failed: {error}")
        assert failure.answer["outcome"] == "conflict"
        assert failure.answer["files"] == ["validation/jin/t/A.json", "validation/jin/t/B.json", ".jin/state"]
        assert sum(argv[1:2] == ["squash"] for argv, _ in calls) == 1
        if scenario in ("take", "commit", "narrow", "commit+narrow"):
            assert ([str(Path.home() / ".local/bin/ccwuji"), *narrow], repo / "zone") in calls
        assert not (repo / ".git" / "codeteam-squash-zone%2Fa").exists()
        assert not (repo / ".git" / "codeteam-commit-zone%2Fa").exists()
        return
    if error is None:
        assert layer.squash(repo, repo / "zone", "main", "zone/a", message, run=run) == \
            layer.Squash("change", "commit", False)
    else:
        with pytest.raises(layer.JjError, match=error) as caught:
            layer.squash(repo, repo / "zone", "main", "zone/a", message, run=run)
        if scenario == "nested":
            assert "pkg/validation/jin/x" in str(caught.value)
            assert "pkg/.jin/y" in str(caught.value)
            assert "ccwuji squash conflict: conflict; nothing was written and no ref moved" in str(caught.value)
            assert caught.value.answer["outcome"] == "conflict"
            assert caught.value.answer["files"] == ["pkg/validation/jin/x", "pkg/.jin/y"]
            assert not shows
    binary = str(Path.home() / ".local/bin/ccwuji")
    expected = [([binary, *args], repo)]
    if scenario in ("receipts", "tree-partial", "tree-none"):
        expected += [([binary, *refresh], repo / "zone"),
                     ([layer.GIT, "ls-tree", "-d", "--name-only", "HEAD", "--", "validation/jin/t", ".jin"], repo / "zone")]
        if scenario != "tree-none":
            expected.append(([binary, *widen], repo / "zone"))
        expected.append(([binary, *commit_files], repo / "zone"))
        if scenario != "tree-none":
            expected.append(([binary, *narrow], repo / "zone"))
        expected.append(([binary, *args], repo))
        assert shows == [["git", "-C", str(repo), "show", f"main:{path}"] for path in
                         ("validation/jin/t/A.json", "validation/jin/t/B.json", ".jin/state")]
    elif scenario == "mixed":
        assert not shows
    assert calls == expected
    record = repo / ".git" / "codeteam-squash-zone%2Fa"
    commit_record = repo / ".git" / "codeteam-commit-zone%2Fa"
    if error is None:
        assert record.exists() and record.read_text() == "change\n"
        assert commit_record.exists() and commit_record.read_text() == "change commit\n"
    else:
        assert not record.exists()
        assert not commit_record.exists()


@pytest.mark.parametrize("scenario", ["ordinary", "receipts", "mixed", "refresh", "paused"],
                         ids=["ordinary", "receipt-conflict", "mixed-conflict", "settle-refresh", "paused-receipts"])
def test_rework(ccwuji_case, monkeypatch, scenario):
    repo, calls, answers, run = ccwuji_case
    record = repo / ".git" / "codeteam-squash-zone%2Fa"
    record.write_text("change\n")
    os.utime(record, ns=(1_000_000_000, 1_000_000_000))
    commit_record = repo / ".git" / "codeteam-commit-zone%2Fa"
    commit_record.write_text("change oldcommit\n")
    ref = ("for-each-ref", "--format=%(contents)", "refs/wuji/squash/a")
    answers[ref] = (0, "review a\n\nWuji-Change-Id: change\n")
    args = ("squash", "a", "--message=review a", "--json", "--actor", "codeteam-land")
    if scenario == "paused":
        run, _, folder, files, shows = _paused_case(ccwuji_case, monkeypatch, args, scenario, "newcommit")
        failure = result = None
        try:
            result = layer.rework(repo, repo / "zone", "main", "zone/a", run=run)
        except layer.JjError as caught:
            failure = caught
        assert failure is None, str(failure)
        assert result == layer.Squash("change", "newcommit", False)
        assert calls == [([layer.GIT, *ref], repo), ([layer.CCWUJI, *args], repo),
                         ([layer.CCWUJI, "status", "--json"], folder),
                         *[([layer.CCWUJI, "resolve", "--json", "--actor", "codeteam-land"], folder)] * 2,
                         ([layer.CCWUJI, *args], repo)]
        assert shows == [["git", "-C", str(repo), "show", f"origin-oid:{path}"] for path in files]
        assert record.read_text() == "change\n" and record.stat().st_mtime_ns == 1_000_000_000
        assert commit_record.read_text() == "change newcommit\n"
        return
    if scenario == "ordinary":
        answers[args] = (0, json.dumps({"verb": "squash", "ok": True, "outcome": "squashed", "lines": [],
                                      "change_id": "change", "commit": "newcommit"}))
    else:
        run, refresh, widen, commit_files, narrow, shows = _receipt_conflict(
            ccwuji_case, monkeypatch, scenario == "mixed", "newcommit", "refresh" if scenario == "refresh" else None)
    if scenario == "refresh":
        with pytest.raises(layer.JjError) as caught:
            layer.rework(repo, repo / "zone", "main", "zone/a", run=run)
        assert str(caught.value) == (
            "ccwuji squash conflict: conflict: validation/jin/t/A.json, validation/jin/t/B.json, .jin/state; "
            "nothing was written and no ref moved; the receipts were not settled: refresh failed: "
            "ccwuji folder refused: refresh blocked")
        assert caught.value.answer["outcome"] == "conflict"
        assert caught.value.answer["files"] == ["validation/jin/t/A.json", "validation/jin/t/B.json", ".jin/state"]
        assert sum(argv[1:2] == ["squash"] for argv, _ in calls) == 1
        assert record.read_text() == "change\n" and record.stat().st_mtime_ns == 1_000_000_000
        assert commit_record.read_text() == "change oldcommit\n"
        return
    if scenario == "mixed":
        with pytest.raises(layer.JjError, match="a/file"):
            layer.rework(repo, repo / "zone", "main", "zone/a", run=run)
        assert not shows
    else:
        assert layer.rework(repo, repo / "zone", "main", "zone/a", run=run) == \
            layer.Squash("change", "newcommit", False)
    if scenario != "ordinary":
        binary = str(Path.home() / ".local/bin/ccwuji")
        expected = [([layer.GIT, *ref], repo), ([binary, *args], repo)]
        if scenario == "receipts":
            expected += [([binary, *refresh], repo / "zone"),
                     ([layer.GIT, "ls-tree", "-d", "--name-only", "HEAD", "--", "validation/jin/t", ".jin"], repo / "zone"),
                     ([binary, *widen], repo / "zone"),
                         ([binary, *commit_files], repo / "zone"), ([binary, *narrow], repo / "zone"),
                         ([binary, *args], repo)]
            assert shows == [["git", "-C", str(repo), "show", f"main:{path}"] for path in
                             ("validation/jin/t/A.json", "validation/jin/t/B.json", ".jin/state")]
        assert calls == expected
    assert record.read_text() == "change\n"
    assert record.stat().st_mtime_ns == 1_000_000_000
    assert commit_record.read_text() == ("change oldcommit\n" if scenario == "mixed" else "change newcommit\n")


@pytest.mark.parametrize("exists", [True, False], ids=["withdrawn", "missing-squash"])
def test_withdraw(ccwuji_case, exists):
    repo, calls, answers, run = ccwuji_case
    record = repo / ".git" / "codeteam-squash-zone%2Fa"
    commit_record = repo / ".git" / "codeteam-commit-zone%2Fa"
    if exists:
        record.write_text("change\n")
        commit_record.write_text("change commit\n")
    answers[("rev-parse", "refs/wuji/squash/a")] = (0, "commit\n") if exists else (1, "")
    args = ("withdraw", "a", "--json", "--actor", "codeteam-land")
    answers[args] = (0, json.dumps({"verb": "withdraw", "ok": True, "outcome": "withdrawn",
                                    "lines": [], "change_id": "change", "withdrawn": "commit"}))
    kept = []
    def keep(commit):
        kept.append((commit, list(calls)))
    if exists:
        assert layer.withdraw(repo, repo / "zone", "main", "zone/a", run=run, keep=keep) == \
            layer.Squash("change", "commit", False)
        assert kept and kept[0][0] == "commit"
        assert all("withdraw" not in argv for argv, _ in kept[0][1])
        assert ([str(Path.home() / ".local/bin/ccwuji"), *args], repo) in calls
        assert not record.exists() and not commit_record.exists()
    else:
        with pytest.raises(layer.JjError, match="zone zone/a has no squash to withdraw"):
            layer.withdraw(repo, repo / "zone", "main", "zone/a", run=run, keep=keep)
        assert not kept
        assert all("withdraw" not in argv for argv, _ in calls)

