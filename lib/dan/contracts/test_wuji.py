# codechi:test rit
"""Exercise the public protocol only. The program fixtures own the external state."""
import pytest

from dan.adapters.wuji import Wuji
from dan.failures.parse_fault_line import parse_fault_line
from dan.model.errors import JjError, WujiRefused
from dan.model.history import Refusal
from dan.model.wuji import MIN_VERSION, lock_held
from dan.paths.fault_log import fault_log_path
from dan.program.wujiflow import workflow


def _refusal(reason, action, *args, **kwargs):
    with pytest.raises(WujiRefused) as caught:
        action(*args, **kwargs)
    error = caught.value
    assert error.outcome is reason
    assert error.answer and error.answer["ok"] is False
    assert error.answer["outcome"] == reason
    assert reason in str(error)
    return error.answer


def test_setup(history):
    """The installed CLI initializes a private Git repo twice and installs its guard."""
    w, repo, _ = history
    assert w.require_version(repo) >= MIN_VERSION
    _refusal(Refusal.NO_CONFIG, w.squash, repo, "a")
    for expected in ("written", "already-done"):
        answer = w.initialize(repo, "main", "integration", {"a": ["a"]}, root_files=("jin.toml",),
                              build_dirs=("target",))
        assert answer["outcome"] == expected
    assert w.install_guard(repo)["outcome"] == "installed"


def test_zone(configured):
    """The CLI creates a zone worktree, commits through Git, then squashes and withdraws the same change."""
    w, repo, write = configured
    zone = repo.parent / "zone"
    made = w.zone_folder(repo, "a", zone)
    assert made["kind"] == "zone" and made["paths"] == ["a"]
    assert w.refresh(zone)["tip"] == made["base"]
    write(zone, "a/file", "edited")
    tip = w.commit_files(zone, ("a/file",), "--subject")["commit"]
    squash = w.squash(repo, "a")
    assert squash["source"] == tip != made["base"]
    out = w.withdraw(repo, "a")
    assert out["withdrawn"] == squash["commit"] and out["change_id"] == squash["change_id"]


def test_folder(configured):
    """The installed CLI must observe the same checkout through widen, narrow, save and removal."""
    w, repo, _ = configured
    folder = repo.parent / "request"
    made = w.request_folder(repo, "a", "r", folder, ("a",))
    assert made["kind"] == "request" and made["request"] == "r"
    assert w.status(folder, wait=False)["base"] == made["base"]
    assert w.widen(folder, ("b",))["paths"] == ["a", "b"]
    assert w.narrow(folder)["paths"] == ["a"]
    assert w.need(folder, ("b/file",))["outcome"] == "needed"
    needed = w.need(folder, ("a/file", "b/file"))
    assert needed["outcome"] == "needed"
    assert [(each["path"], each["added"]) for each in needed["paths"]] == [("a/file", True), ("b/file", False)]
    assert w.release(folder)["outcome"] == "not-on-partners"
    assert w.save(folder, ("a/file",), "unchanged")["outcome"] == "unchanged"
    assert w.remove(repo, folder, drop=True)["outcome"] == "removed"
    with pytest.raises(JjError) as caught:
        w.status(folder)
    assert caught.value.answer is None and f"no folder at {folder}" in str(caught.value)


def _save(history, name, zone="a"):
    w, repo, write = history
    folder = repo.parent / name
    w.request_folder(repo, zone, name, folder, ("a",))
    write(folder, "a/file", name)
    answer = w.save(folder, ("a/file",), "save " + name)
    assert answer["saved"] == [{"path": "a/file", "change": "modified"}]
    return folder


def land_approved(history):
    w, repo, _ = history
    assert w.squash(repo, "a")["outcome"] == Refusal.NOTHING_TO_SQUASH
    joined = w.join(_save(history, "r1"))
    assert joined["outcome"] == "joined"
    squash = w.squash(repo, "a", "--subject")
    assert squash["source"] == joined["to"]
    tip = squash["commit"]
    assert w.rereview(repo, tip, tip)["same_patch"]
    assert w.would_merge(repo, tip)["outcome"] == "merges"
    assert _refusal(Refusal.EVIDENCE_MISSING, w.land, repo, tip)["missing"] == ["approval"]
    assert w.add_evidence(repo, "approval", tip)["record"]["actor"] == "codeteam-land"
    return w.land(repo, tip)["integration"], tip


@pytest.mark.parametrize(
    ("names", "expected"),
    [
        pytest.param(("hotfix-tested", "approval"), frozenset({"approval", "hotfix-tested"}), id="written"),
        pytest.param((), frozenset(), id="empty"),
        pytest.param((), None, id="unknown"),
    ],
)
def test_list_evidence(configured, names, expected):
    w, repo, _ = configured
    commit = w.zone_folder(repo, "a", repo.parent / "zone")["base"]
    for name in names:
        w.add_evidence(repo, name, commit)
    if expected is None:
        _refusal(Refusal.REFUSED, w.list_evidence, repo, "0123456789abcdef0123456789abcdef01234567")
    else:
        assert w.list_evidence(repo, commit) == expected


def test_promote(promotable):
    (w, repo, write), landed, remote_tip = promotable
    zone = repo.parent / "zone"
    w.zone_folder(repo, "b", zone)
    write(zone, "b/file", "fork")
    fork = w.commit_files(zone, ("b/file",), "--subject")["commit"]
    base = remote_tip()
    promoted = w.promote(repo, "stable", landed)
    assert promoted["outcome"] == "promoted"
    assert promoted["branch"] == "stable"
    assert promoted["from"] == base and promoted["to"] == landed
    assert promoted["pushed"] is True
    assert remote_tip() == landed
    with pytest.raises(WujiRefused) as caught:
        w.promote(repo, "stable", fork)
    assert caught.value.answer["outcome"] == "not-forward"
    assert caught.value.answer["exit"] == 3
    assert caught.value.answer["found"] == landed and caught.value.answer["to"] == fork
    assert remote_tip() == landed


def test_publication(approved):
    """The installed CLI checks evidence across join, backout and local publication in a new repository."""
    (w, repo, _), (landed, tip) = approved
    assert w.back_out(repo)["integration"] != landed
    landed = w.land(repo, tip)["integration"]
    assert _refusal(Refusal.EVIDENCE_MISSING, w.publish, repo, push=False)["commit"] == landed
    assert w.add_evidence(repo, "g7-passed", landed)["record"]["commit"] == landed
    published = w.publish(repo, push=False)
    assert published["origin"] == landed and not published["pushed"]
    with pytest.raises(WujiRefused) as caught:
        w.after_publish(repo, None, ("a", "b"))
    assert caught.value.answer["exit"] == 3
    assert caught.value.answer["outcome"] == "refused", caught.value.answer
    assert any("zone a's squash" in line and "is on origin: --move replays only after a hotfix" in line
               for line in caught.value.answer["lines"])
    assert set(w.after_publish(repo, "a", ("b",))["moved"]) == {"a", "b"}


def test_conflict(configured):
    """Two real request folders must diverge before the installed CLI can pause and resolve a join."""
    w, _, write = configured
    first, second = _save(configured, "r1"), _save(configured, "r2")
    w.join(first)
    conflict = _refusal(Refusal.CONFLICTED, w.join, second)
    assert conflict["files"] == ["a/file"] and conflict["exit"] == 1
    paused = w.status(second)
    assert paused["outcome"] == "paused" and paused["paused_commit"] == conflict["commit"]
    assert _refusal(Refusal.FILES_WRITTEN, w.resolve, second)["files"] == conflict["files"]
    _refusal(Refusal.STILL_MARKED, w.resolve, second)
    write(second, "a/file", "fixed")
    assert w.resolve(second)["outcome"] == "rebased"
    assert w.join(second)["outcome"] == "joined"


def test_origin_moved(approved, advance_origin):
    """The CLI needs an approved integration commit and a separately advanced local origin."""
    (w, repo, _), (landed, _) = approved
    w.add_evidence(repo, "g7-passed", landed)
    advance_origin()
    answer = _refusal(Refusal.ORIGIN_MOVED, w.publish, repo, push=False)
    assert answer["exit"] == 3 and not answer["pushed"]
    assert answer["found"] == answer["integration"] != landed


def test_partners(configured):
    """The CLI creates two zone worktrees and a partnered request before refreshing the merge."""
    w, repo, write = configured
    zone = repo.parent / "zone"
    w.zone_folder(repo, "b", zone)
    write(zone, "b/file", "partner")
    tip = w.commit_files(zone, ("b/file",), "partner")["commit"]
    folder = repo.parent / "partnered"
    made = w.request_folder(repo, "a", "r", folder, ("a",), partners=("b",))
    expected = [{"zone": "b", "tip": tip}]
    assert w.status(folder)["partners"] == expected
    released = w.release(folder)
    assert released["outcome"] == "released"
    assert released["from"] == made["base"]
    assert released["to"] == released["base"]
    assert w.status(folder)["base"] == released["base"]
    assert not w.status(folder)["partners"]
    own = repo.parent / "own"
    w.zone_folder(repo, "a", own)
    answer = w.refresh(own, ("b",))
    assert answer["merge"] and answer["partners"] == expected


def test_merge_conflict(approved):
    """Two independently approved tips in a private repository exercise both CLI conflict checks."""
    configured, _ = approved
    w, repo, _ = configured
    w.join(_save(configured, "other", "b"))
    tip = w.squash(repo, "b")["commit"]
    w.add_evidence(repo, "approval", tip)
    for action in (w.would_merge, w.land):
        assert _refusal(Refusal.CONFLICT, action, repo, tip)["files"] == ["a/file"]


def test_busy(configured, hold_land):
    """The CLI verifies both outcomes against a real repository lock."""
    w, repo, _ = configured
    busy = _refusal(Refusal.BUSY, w.after_publish, repo, None, ("a",))
    assert busy["exit"] == 4
    hold_land()
    assert w.after_publish(repo, None, ("a",))["ok"]


@pytest.mark.parametrize("wait", [False, True], ids=["no-wait", "wait"])
def test_join_wait(configured, hold_join, wait):
    w, _, _ = configured
    folder, release_later = hold_join
    if not wait:
        released = release_later()
        answer = _refusal(Refusal.BUSY, w.join, folder, wait=False)
        assert answer["exit"] == 4
        held = lock_held(answer)
        assert held and "join-a.lock is held by" in held
        w.clock.sleep(1)
        assert released.wait(5)
        assert w.join(folder)["outcome"] == "joined"
    else:
        released = release_later()
        assert w.join(folder)["outcome"] == "joined"
        assert released.is_set()


def test_fold(configured):
    """The CLI joins two separate worktrees and folds their commits into one review."""
    w, repo, _ = configured
    first = _save(configured, "first")
    w.join(first)
    w.remove(repo, first)
    original = w.squash(repo, "a", "review")
    w.join(_save(configured, "fix"))
    updated = w.squash(repo, "a", fix="fix")
    assert updated["change_id"] == original["change_id"]
    assert updated["commit"] != original["commit"]
    assert not w.rereview(repo, original["commit"], updated["commit"])["same_patch"]


def test_transport_error(broken_wuji, tmp_path):
    for w in broken_wuji:
        with pytest.raises(JjError, match="ccwuji") as caught:
            w.require_version(tmp_path)
        assert caught.value.answer is None


def test_stale_index(stale_request, capsys):
    """The CLI creates a real request and checks the empty Git lock with lsof before retrying."""
    w, folder, lock = stale_request
    assert w.save(folder, ("a/file",), "edited")["written"]
    assert not lock.exists()
    assert capsys.readouterr().err == f"removed stale {lock}: 0 bytes and no process holds it\n"


def test_nonempty_index(stale_request):
    """A real request and Git save exercise refusal with a nonempty index lock on disk."""
    w, folder, lock = stale_request
    lock.write_bytes(b"content")
    with pytest.raises(JjError, match="index.lock"):
        w.save(folder, ("a/file",), "edited")
    assert lock.read_bytes() == b"content"


def test_paused_zone(configured):
    """The CLI must publish a conflicting tip before the same zone can be resumed and squashed."""
    w, repo, write = configured
    w.join(_save(configured, "other", "b"))
    zone = repo.parent / "zone"
    w.zone_folder(repo, "b", zone)
    w.widen(zone, ("a",))
    landed, _ = land_approved(configured)
    w.add_evidence(repo, "ccjin-proven", landed)
    w.publish(repo, push=False)
    conflict = w.after_publish(repo, "a", ("b",))
    assert conflict["moved"] == ["a"] and conflict["conflicted"] == ["b"]
    assert "a/file" in conflict["lines"]
    paused = w.status(zone)["paused"]
    assert paused["files"] == ["a/file"] and paused["onto"] == landed
    assert conflict["paused"][0]["commit"] == paused["commit"]
    refused = _refusal(Refusal.ZONE_PAUSED, w.squash, repo, "b")
    assert refused["paused_folder"] == str(zone)
    _refusal(Refusal.FILES_WRITTEN, w.resolve, zone, zone=True)
    write(zone, "a/file", "resolved")
    assert w.resolve(zone, zone=True)["ok"]
    assert w.squash(repo, "b")["commit"]


def test_lock_notice(busy_folder, capsys):
    w, folder, holder = busy_folder
    _refusal(Refusal.BUSY, w.widen, folder, ("docs",), wait=False)
    assert capsys.readouterr().err == ""
    assert w.widen(folder, ("docs",))["ok"]
    assert capsys.readouterr().err == f"ccwuji folder widen: waiting for a held lock: {holder}\n"


@pytest.mark.parametrize(
    ("held", "count", "elapsed", "bound"),
    [
        pytest.param(1700, 0, None, None, id="under-threshold"),
        pytest.param(1900, 1, None, None, id="over-threshold"),
        pytest.param(3700, 1, None, None, id="long-wait"),
        pytest.param(100000, 1, 100000, None, id="unbounded"),
        pytest.param(50, 0, None, 60, id="bound-under"),
        pytest.param(120, 1, None, 60, id="bound-over"),
    ],
)
def test_lock_wait_fault(held_busy_folder, held, count, elapsed, bound):
    w, folder, clock, _, faults = held_busy_folder(held)
    if bound is not None:
        w = Wuji(w.proc, w.files, clock, binary="wuji", env={}, fault_log=w.fault_log, bound=bound)
    start = clock.monotonic()
    assert w.widen(folder, ("docs",))["ok"] is True
    records = faults()
    assert len(records) == count
    for record in records:
        assert record is not None
        assert (record.reason, record.tool, record.folder) == ("lock-wait", "ccdan", str(folder))
        if bound is not None:
            assert record.minutes_lost == bound / 60
    if elapsed is not None:
        assert clock.monotonic() - start == elapsed


@pytest.mark.parametrize(
    ("manifest", "minutes"),
    [
        pytest.param("[land]\nlock_wait_deadline_s = 60\n", [1.0], id="manifest-bound"),
        pytest.param(None, [], id="no-manifest"),
    ],
)
def test_workflow_lock_wait_bound(held_busy_folder, monkeypatch, manifest, minutes):
    w, folder, clock, _, _ = held_busy_folder(120)
    if manifest is None:
        monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    else:
        w.files.write_text(folder / "team.toml", manifest)
        monkeypatch.setenv("CODETEAM_MANIFEST", str(folder / "team.toml"))
    flow = workflow(proc=w.proc, files=w.files, clock=clock, binary="wuji")
    assert flow.codeteam_ccwuji(["folder", "widen", str(folder), "docs"], folder)["ok"] is True
    path = fault_log_path(w.files.expanduser("~"))
    records = [parse_fault_line(line) for line in w.files.read_text(path).splitlines()] if w.files.exists(path) else []
    assert len(records) == len(minutes)
    for record, expected in zip(records, minutes):
        assert record is not None
        assert record.minutes_lost == expected


def test_save_push_lock_wait_bounded(held_busy_folder):
    w, folder, clock, _, _ = held_busy_folder(100000)
    start = clock.monotonic()
    with pytest.raises(WujiRefused) as caught:
        w.save_push(folder)
    assert caught.value.answer["outcome"] == "timeout"
    assert 595 <= clock.monotonic() - start <= 600


def test_prechecked_request(configured):
    """A private Git repository and a real request verify the prechecked CLI path."""
    w, repo, _ = configured
    folder = repo.parent / "prechecked"
    assert w.require_version(repo) >= MIN_VERSION
    made = w.request_folder(repo, "a", "prechecked", folder, ("a",), version_checked=True)
    assert made["kind"] == "request" and made["request"] == "prechecked"
    assert w.status(folder)["base"] == made["base"]


def test_squash_without(configured):
    """The CLI joins two requests before reconstructing the first patch without the second."""
    w, repo, write = configured
    w.join(_save(configured, "first"))
    original = w.squash(repo, "a", "original")
    folder = repo.parent / "next"
    w.request_folder(repo, "a", "next", folder, ("a",))
    write(folder, "a/extra", "later")
    w.save(folder, ("a/extra",), "later")
    w.join(folder)
    revised = w.squash(repo, "a", "original", without=("next",))
    assert revised["change_id"] == original["change_id"]
    assert w.rereview(repo, original["commit"], revised["commit"])["same_patch"]


@pytest.mark.parametrize("foreign", [False, True])
def test_guard_setup(guard_repo, foreign):
    """The installed CLI inspects real hook files in a private Git repository."""
    import json

    wuji, repo, files = guard_repo
    hooks = repo / ".git/hooks"
    files.ensure_folder(hooks)
    before = set(files.walk_files(hooks))
    if foreign:
        for name in ("pre-push", "reference-transaction"):
            files.write_text(hooks / name, "#!/bin/sh\nexit 0\n", mode=0o755)
    assert wuji.initialize(repo, "main", "integration", {"a": ["a"]})["outcome"] == "written"
    config = json.loads(files.read_text(repo / ".git/wuji/config.json"))
    assert config["evidence"] == {"land": ["approval"],
                                  "publish": ["ccjin-proven|g7-passed|comments-only|g7-no-new-failure"],
                                  "hotfix": ["hotfix-tested"]}
    if foreign:
        with pytest.raises(WujiRefused) as caught:
            wuji.install_guard(repo)
        assert any(name in str(caught.value) for name in ("pre-push", "reference-transaction"))
        assert caught.value.answer is not None
    else:
        wuji.install_guard(repo)
        assert any(files.executable(path) for path in set(files.walk_files(hooks)) - before)


@pytest.mark.parametrize(
    "case",
    [
        pytest.param("sentence", id="sentence"),
        pytest.param("no-sentence", id="no-sentence"),
        pytest.param("retry-nothing-new", id="retry-nothing-new"),
        pytest.param("push-refused", id="push-refused"),
        pytest.param("check-mismatch", id="check-mismatch"),
        pytest.param("remote-unreachable", id="remote-unreachable"),
        pytest.param("no-remote", id="no-remote"),
        pytest.param("remote-diverged", id="remote-diverged"),
        pytest.param("rebase-replaces", id="rebase-replaces"),
        pytest.param("timeout", id="timeout"),
        pytest.param("dirty-survives", id="dirty-survives"),
    ],
)
def test_save_push(save_push, case):
    rig = save_push(checkpoint_remote=None) if case == "no-remote" else save_push()
    w, folder = rig.w, rig.folder
    initial = rig.local_tip()
    rig.write("a/file", "first edit")

    if case in {"no-sentence", "retry-nothing-new", "remote-diverged", "rebase-replaces"}:
        first = w.save_push(folder, ("a/file",), "s")
        assert first["ok"] is True and first["outcome"] == "pushed"
        assert rig.remote_tip() == first["commit"]
        if case == "no-sentence":
            rig.write("a/file", "second edit")
            answer = w.save_push(folder)
            assert {k: answer[k] for k in ("ok", "outcome", "saved", "commit", "remote", "ref",
                                           "remote_commit", "kept", "reason")} == {
                "ok": True, "outcome": "already-pushed", "saved": [], "commit": first["commit"],
                "remote": "checkpoint", "ref": "refs/heads/req/a/r", "remote_commit": rig.remote_tip(),
                "kept": None, "reason": None,
            }
            assert answer["commit"] == answer["remote_commit"]
            assert "a/file" in answer["unsaved"]
            return
        if case == "retry-nothing-new":
            answer = w.save_push(folder, ("a/file",), "s")
            assert {k: answer[k] for k in ("ok", "exit", "outcome", "saved", "commit", "remote", "ref",
                                           "remote_commit", "unsaved", "kept", "reason")} == {
                "ok": True, "exit": 0, "outcome": "already-pushed", "saved": [], "commit": first["commit"],
                "remote": "checkpoint", "ref": "refs/heads/req/a/r", "remote_commit": rig.remote_tip(),
                "unsaved": [], "kept": None, "reason": None,
            }
            assert answer["commit"] == answer["remote_commit"]
            return
        if case == "rebase-replaces":
            new = rig.rebase()
            answer = w.save_push(folder)
            assert answer["ok"] is True and answer["outcome"] == "pushed"
            assert answer["commit"] == answer["remote_commit"] == rig.remote_tip() == new
            return
        foreign = rig.diverge()
        rig.write("a/file", "second edit")
        answer = _refusal(Refusal.REMOTE_DIVERGED, w.save_push, folder, ("a/file",), "s")
        assert answer["exit"] == 3
        assert rig.remote_tip() == foreign
        return

    if case == "sentence":
        answer = w.save_push(folder, ("a/file",), "save r")
        assert {k: answer[k] for k in ("ok", "exit", "outcome", "saved", "commit", "remote", "ref",
                                       "remote_commit", "unsaved", "kept", "reason")} == {
            "ok": True, "exit": 0, "outcome": "pushed", "saved": [{"path": "a/file", "change": "modified"}],
            "commit": rig.local_tip(), "remote": "checkpoint", "ref": "refs/heads/req/a/r",
            "remote_commit": rig.remote_tip(), "unsaved": [], "kept": None, "reason": None,
        }
        assert answer["commit"] == answer["remote_commit"]
        return

    if case == "no-remote":
        answer = _refusal(Refusal.NO_REMOTE, w.save_push, folder, ("a/file",), "s")
        assert {k: answer[k] for k in ("exit", "saved", "commit", "remote", "ref", "remote_commit",
                                       "unsaved", "kept", "reason")} == {
            "exit": 2, "saved": [], "commit": None, "remote": None, "ref": "refs/heads/req/a/r",
            "remote_commit": None, "unsaved": [], "kept": None, "reason": None,
        }
        assert rig.local_tip() == initial
        return

    if case == "timeout":
        alive = rig.hang()
        _refusal(Refusal.TIMEOUT, w.save_push, folder, ("a/file",), "s", timeout=2)
        assert alive() is False
        return

    if case in {"push-refused", "dirty-survives"}:
        if case == "dirty-survives":
            rig.write("a/extra", "keep this edit")
        rig.refuse_push()
    elif case == "check-mismatch":
        rig.mismatch()
    elif case == "remote-unreachable":
        rig.unreachable()

    reason = Refusal.PUSH_REFUSED if case == "dirty-survives" else Refusal(case)
    answer = _refusal(reason, w.save_push, folder, ("a/file",), "s")
    assert answer["exit"] == {"push-refused": 3, "dirty-survives": 3, "check-mismatch": 5,
                              "remote-unreachable": 5}[case]
    assert rig.local_tip() == answer["commit"] != initial
    if case == "dirty-survives":
        assert rig.text("a/extra") == "keep this edit"
    elif case == "push-refused":
        assert rig.local_tip() != rig.remote_tip()
        rig.allow_push()
        retry = w.save_push(folder)
        assert retry["ok"] is True and retry["outcome"] == "pushed"
        assert rig.remote_tip() == rig.local_tip()
    elif case == "check-mismatch":
        assert answer["remote_commit"] != answer["commit"]
