"""G6–G8, validation and the squash/show/approval review-rework drive, joined to
real jj, Git, locks and disposable teams.

Reuse the S-6 containment and actual-home config guard of the `sandbox` fixture
in tests/integration/test_land_v55_real.py. No live team, runner daemon, remote
service or CodeGraph index participates.
"""

from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
from runpy import run_path
import select
import shlex

import pytest

# Reuse only the fixtures (sandbox and the repository_seed it needs); the integration module and its group mark
# stay in place.
_REAL = run_path(str(Path(__file__).resolve().parents[1] / "integration" / "test_land_v55_real.py"))
sandbox, repository_seed = _REAL["sandbox"], _REAL["repository_seed"]
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "validation",
    reason="validation group only; run with CODETEAM_TEST_GROUP=validation",
)


def _record(box, name):
    return json.loads((box.land_dir / name).read_text())


def _rows(box, name):
    return [json.loads(line) for line in (box.land_dir / name).read_text().splitlines()]


def _approved_squash(box, zone="app", name="feature", path="app/a.txt",
                     contents="reviewed feature\n"):
    tree = Path(box.land("wo-cut", zone, name).stdout.strip())
    (tree / path).write_text(contents)
    box.jj("commit", "-m", name, cwd=tree)
    box.land("join", name)
    # Join retires the request workspace; run ZIT before §9.
    box.land("zit", zone)
    verb, change, commit = box.land("squash", zone, "-m", name).stdout.split()
    assert verb == "squash"
    box.land("approve", change, commit)
    return change, commit


def _external_move(box, bookmark, path, contents):
    box.jj("new", bookmark)
    (box.repo / path).write_text(contents)
    box.jj("commit", "-m", f"external {bookmark} move")
    box.jj("bookmark", "move", bookmark, "--to", "@-")
    return box.commit_id(bookmark)


@contextmanager
def _held_zit(box, zone):
    # The fixture's real repository lock is shared with the CLI child process.
    with (box.repo / ".jj" / f"codeteam-zit-zone%2F{zone}.lock").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def test_land_change_joins_approved_squash_and_integration_without_publishing(sandbox):
    box = sandbox
    change, commit = _approved_squash(box)
    result = box.land("land-change", change)
    waiting = _record(box, "v55-landing.json")
    merge = box.commit_id("integration")
    assert waiting["change_id"] == change
    assert waiting["commit"] == commit
    assert waiting["zone"] == "app"
    assert waiting["base"] == box.seed
    assert waiting["position"] == merge
    assert waiting["changed"] == ["app/a.txt"]
    assert box.git("show", "-s", "--format=%P", merge).stdout.split() == [box.seed, commit]
    assert box.git("show", "integration:app/a.txt").stdout == "reviewed feature\n"
    assert box.commit_id("main") == box.seed
    assert box.git("show", "main:app/a.txt").stdout == "app seed\n"
    assert box.commit_id(change) == commit
    assert box.commit_id("zone/app") == commit
    folder = box.team / "jj-integration"
    assert folder in box.git_worktrees()
    assert (folder / "other" / "hidden.txt").read_text() == "excluded\n"
    assert "app/a.txt" in result.stdout
    assert _record(box, "v55-positions.json")["refs"] == {
        "refs/heads/main": box.seed, "refs/heads/integration": merge,
    }


def test_land_change_conflict_returns_same_squash_without_moving_integration(sandbox):
    box = sandbox
    change, commit = _approved_squash(box)
    before = _external_move(box, "integration", "app/a.txt", "competing integration edit\n")
    box.land("accept-positions")
    result = box.land("land-change", change, expected=2)
    assert f"conflicted {change}: back to zone/app" in result.stdout
    assert "app/a.txt" in result.stdout
    assert box.commit_id("integration") == before
    assert box.commit_id("main") == box.seed
    assert box.git("show", "integration:app/a.txt").stdout == "competing integration edit\n"
    assert box.commit_id(change) == commit
    assert box.commit_id("zone/app") == commit
    assert box.jj("file", "show", "-r", change, "app/a.txt").stdout == "reviewed feature\n"
    assert not (box.land_dir / "v55-landing.json").exists()
    assert box.jj("log", "--no-graph", "-r", "conflicts()", "-T", "commit_id").stdout == ""


@pytest.mark.parametrize("bookmark", ["main", "integration"])
def test_land_change_s1_guard_joins_recorded_positions_and_real_refs(sandbox, bookmark):
    box = sandbox
    change, commit = _approved_squash(box)
    box.land("accept-positions")
    recorded = (box.land_dir / "v55-positions.json").read_bytes()
    moved = _external_move(box, bookmark, "app/b.txt", "outside the landing tool\n")
    result = box.land("land-change", change, expected=5)
    assert "guard holds landings" in result.stderr
    assert box.commit_id(bookmark) == moved
    other = "integration" if bookmark == "main" else "main"
    assert box.commit_id(other) == box.seed
    assert (box.land_dir / "v55-positions.json").read_bytes() == recorded
    stopped = _record(box, "v55-stopped.json")
    assert stopped["recorded"] == {
        "refs/heads/main": box.seed, "refs/heads/integration": box.seed,
    }
    assert stopped["current"][f"refs/heads/{bookmark}"] == moved
    assert box.commit_id(change) == commit
    assert not (box.land_dir / "v55-landing.json").exists()
    assert not (box.team / "jj-integration").exists()


def test_land_change_held_real_zit_lock_exits_three_and_can_retry(sandbox):
    box = sandbox
    change, commit = _approved_squash(box)
    with _held_zit(box, "app"):
        result = box.land("land-change", change, expected=3)
        assert "zone/app holds its ZIT lock" in result.stderr
        assert box.commit_id("integration") == box.seed
        assert box.commit_id("main") == box.seed
        assert box.commit_id(change) == commit
        assert not (box.land_dir / "v55-landing.json").exists()
        assert not (box.team / "jj-integration").exists()
    box.land("land-change", change)
    assert _record(box, "v55-landing.json")["change_id"] == change
    assert box.git("show", "integration:app/a.txt").stdout == "reviewed feature\n"


def test_fail_verdict_resets_real_merge_and_returns_reworkable_permanent_change(sandbox):
    box = sandbox
    change, commit = _approved_squash(box)
    box.land("land-change", change)
    result = box.land("land-verdict", change, "fail", "--failure", "app/a.txt:1 wrong outcome")
    assert f"failed {change}: integration back on" in result.stdout
    assert "back to zone/app" in result.stdout
    assert box.commit_id("integration") == box.seed
    assert box.commit_id("main") == box.seed
    assert box.commit_id(change) == commit
    assert box.commit_id("zone/app") == commit
    assert box.git("show", "integration:app/a.txt").stdout == "app seed\n"
    assert not (box.land_dir / "v55-landing.json").exists()
    assert not (box.land_dir / "v55-published.jsonl").exists()
    assert box.jj("log", "--no-graph", "-r", "merges()", "-T", "commit_id").stdout == ""
    tree = box.cut("repair")
    (tree / "app" / "b.txt").write_text("fix after failed integration\n")
    box.jj("commit", "-m", "repair", cwd=tree)
    box.land("join", "repair")
    # S-26: a rework refuses while a request folder sits on the squash; join removed this one.
    box.land("zit", "app")
    verb, returned, rewritten = box.land("squash", "app", "-m", "repair").stdout.split()
    assert verb == "rework"
    assert returned == change
    assert rewritten != commit
    assert box.jj("file", "show", "-r", change, "app/a.txt").stdout == "reviewed feature\n"
    assert box.jj("file", "show", "-r", change, "app/b.txt").stdout == "fix after failed integration\n"
    assert box.commit_id("integration") == box.seed


def test_pass_verdict_publishes_locally_moves_newer_zone_work_and_rerecords_approval(sandbox):
    box = sandbox
    change, _ = _approved_squash(box)
    library, approved = _approved_squash(
        box, "lib", "library", "lib/l.txt", "approved library update\n",
    )
    tree = box.cut("next-app-work")
    (tree / "app" / "b.txt").write_text("newer app work\n")
    box.jj("commit", "-m", "next app work", cwd=tree)
    box.land("join", "next-app-work")
    box.land("zit", "app")
    box.land("land-change", change)
    published = box.commit_id("integration")
    result = box.land("land-verdict", change, "pass")
    assert f"published {change} to main at {published}" in result.stdout
    assert box.commit_id("main") == published
    assert box.commit_id("integration") == published
    assert box.git("show", "main:app/a.txt").stdout == "reviewed feature\n"
    assert box.git("show", "main:app/b.txt").stdout == "second app file\n"
    assert box.git("show", "main:lib/l.txt").stdout == "dependency\n"
    newer = box.commit_id("zone/app")
    box.git("merge-base", "--is-ancestor", published, newer)
    assert box.git("show", "zone/app:app/b.txt").stdout == "newer app work\n"
    moved = box.commit_id(library)
    assert moved != approved
    box.git("merge-base", "--is-ancestor", published, moved)
    assert box.jj("interdiff", "--from", approved, "--to", library).stdout == ""
    assert box.jj("file", "show", "-r", library, "lib/l.txt").stdout == "approved library update\n"
    approval = _record(box, f"approvals/{moved}.json")
    assert approval["zone"] == "lib"
    assert approval["commit_id"] == moved
    assert approval["previous"] == approved
    assert approval["how"] == "re-record"
    assert f"re-recorded {library} {moved} (moved, unchanged)" in result.stdout
    publication, = _rows(box, "v55-published.jsonl")
    assert publication["commit"] == published
    assert publication["change_id"] == change
    assert publication["zone"] == "app"
    assert publication["time"]
    assert not (box.land_dir / "v55-landing.json").exists()
    assert not (box.land_dir / "v55-moves.json").exists()
    # S-5: publication does not push even to this fixture's disposable Git remote.
    assert box.git("ls-remote", "origin", "refs/heads/main").stdout.split()[0] == box.seed


def test_refused_publish_resets_to_origin_and_lands_again_to_publish(sandbox):
    # SPEC v5.5:98 (G8): refused, integration goes back to origin (where it is now) and the squash lands again from
    # step 1; the re-landed squash then publishes (e2e run F1, 2026-11-13).
    box = sandbox
    change, commit = _approved_squash(box)
    box.land("land-change", change)
    external = _external_move(box, "main", "lib/l.txt", "new base outside publisher\n")
    result = box.land("land-verdict", change, "pass", expected=3)
    assert "publish refused" in result.stderr
    assert "land it again from G6" in result.stderr
    assert box.commit_id("main") == external
    assert box.commit_id("integration") == external
    assert box.commit_id(change) == commit
    assert not (box.land_dir / "v55-landing.json").exists()
    assert not (box.land_dir / "v55-published.jsonl").exists()
    box.land("land-verdict", change, "pass", expected=5)
    # Explicit recovery from the external ref move, rather than bypassing S-1.
    box.land("accept-positions")
    box.land("land-change", change)
    assert _record(box, "v55-landing.json")["base"] == external
    published = box.commit_id("integration")
    result = box.land("land-verdict", change, "pass")
    assert f"published {change} to main at {published}" in result.stdout
    assert box.commit_id("main") == published
    box.git("merge-base", "--is-ancestor", external, published)
    assert box.git("show", "main:lib/l.txt").stdout == "new base outside publisher\n"
    assert not (box.land_dir / "v55-landing.json").exists()


@pytest.mark.parametrize("defer", ["zit", "request"])
def test_publish_defers_locked_or_requested_zone_and_queue_pass_retries(sandbox, defer):
    box = sandbox
    change, _ = _approved_squash(box)
    library, before = _approved_squash(
        box, "lib", "library", "lib/l.txt", "waiting library change\n",
    )
    request = None
    if defer == "request":
        request = Path(box.land("wo-cut", "lib", "open-library").stdout.strip())
        (request / "lib" / "l.txt").write_text("request work stays with its agent\n")
        request_commit = box.commit_id("@", cwd=request)
    box.land("land-change", change)
    published = box.commit_id("integration")
    if defer == "zit":
        with _held_zit(box, "lib"):
            box.land("land-verdict", change, "pass")
    else:
        box.land("land-verdict", change, "pass")
    assert box.commit_id("main") == published
    assert box.commit_id(library) == before
    waiting = _record(box, "v55-moves.json")
    assert waiting == {"lib": "later" if defer == "zit" else "requests"}
    if request is not None:
        assert box.commit_id("@", cwd=request) == request_commit
        assert (request / "lib" / "l.txt").read_text() == "request work stays with its agent\n"
        # The test owns this work; retire its RWT after committing, not under an agent.
        box.jj("commit", "-m", "park request work", cwd=request)
        box.land("folder-remove", "open-library")
    box.land("queue-run", "--once")
    moved = box.commit_id(library)
    assert moved != before
    box.git("merge-base", "--is-ancestor", published, moved)
    assert box.jj("file", "show", "-r", library, "lib/l.txt").stdout == "waiting library change\n"
    record = _record(box, f"approvals/{moved}.json")
    assert record["zone"] == "lib"
    assert record["commit_id"] == moved
    assert not (box.land_dir / "v55-moves.json").exists()


def _notice(fd):
    # A pipe synchronizes with the asynchronous notification child, without sleeps
    # or racing a regular-file read. The bound diagnoses a missing notice, not speed.
    data = b""
    while data.count(b"\n") < 3:
        ready, _, _ = select.select([fd], [], [], 60)
        assert ready, f"notification child did not send a complete notice: {data!r}"
        data += os.read(fd, 65536)
    return data.decode().splitlines()


def test_validate_run_joins_published_base_local_suite_and_fix_forward_not_promotion(sandbox):
    box = sandbox
    change, _ = _approved_squash(box)
    box.land("land-change", change)
    box.land("land-verdict", change, "pass")
    failed_base = box.commit_id("main")
    assert box.commit_id("landing") == box.seed
    # Only the Git-only validation clone gets a private HOME for land-check logs.
    # All jj commands and the fixture's ~/.config/jj guard retain the real HOME.
    validation_home = box.root / "validation-home"
    validation_home.mkdir()
    clone = box.root / "validation-clone"
    suite = ('if test "$CODETEAM_TEST_GROUP" = validation && '
             'test "$(cat app/a.txt)" = "fixed feature"; then exit 0; '
             "else printf 'FAILED ZONES: lib\\n'; exit 1; fi")
    with box.manifest.open("a") as manifest:
        manifest.write(f'''\n[land.validate]
local = true
path = {json.dumps(str(clone))}
suite = {json.dumps(suite)}
toolchain = ["true"]
[land.validate.remote_env]
HOME = {json.dumps(str(validation_home))}
''')
    box.env["CODETEAM_QUEUE_DIR"] = str(box.root / "queue-state" / "queue")
    box.land("alpha-install")
    fifo = box.root / "validation-notices"
    os.mkfifo(fifo)
    notify = ("case {text} in FIX-FORWARD*) printf '%s\\n' {kind} {to} {text} > "
              + shlex.quote(str(fifo)) + ";; esac")
    text = box.manifest.read_text()
    assert 'notify = "true"' in text
    box.manifest.write_text(text.replace('notify = "true"', f"notify = {json.dumps(notify)}", 1))
    fd = os.open(fifo, os.O_RDWR | os.O_NONBLOCK)
    try:
        box.land("validate-run", "--once")
        kind, recipient, message = _notice(fd)
        assert kind == "REQUEST"
        assert recipient == "Coord-app"
        assert "FIX-FORWARD validation#1 | zone app | test lib" in message
        assert "squash app --fixes validation#1" in message
        assert "land <wo>" not in message
        assert failed_base[:10] in message
        failed = _rows(box, "validation-results.jsonl")
        assert len(failed) == 1
        assert failed[0]["commit"] == failed_base
        assert failed[0]["result"] == "fail"
        assert [(test["name"], test["result"]) for test in failed[0]["tests"]] == [("lib", "fail")]
        finding, = _record(box, "findings/validation.json")
        assert finding["zone"] == "app"  # Publishing zone, not the failing test's lib zone.
        assert finding["state"] == "open"
        assert finding["commits"] == [failed_base]
        assert box.commit_id("main") == failed_base
        assert box.commit_id("integration") == failed_base
        # Reaching the same validation target again does not create another run.
        box.land("validate-run", "--once")
        assert _rows(box, "validation-results.jsonl") == failed
        fixed, _ = _approved_squash(box, name="fix", contents="fixed feature\n")
        box.land("land-change", fixed)
        box.land("land-verdict", fixed, "pass")
        fixed_base = box.commit_id("main")
        box.land("validate-run", "--once")
        rows = _rows(box, "validation-results.jsonl")
        assert [(row["commit"], row["result"]) for row in rows] == [
            (failed_base, "fail"), (fixed_base, "pass"),
        ]
        assert (clone / "app" / "a.txt").read_text() == "fixed feature\n"
        assert box.git("rev-parse", "HEAD", cwd=clone).stdout.strip() == fixed_base
        finding, = _record(box, "findings/validation.json")
        assert finding["state"] == "closed"
        assert finding["closed_at"] == fixed_base
        assert box.commit_id("main") == fixed_base
        assert box.commit_id("integration") == fixed_base
        assert box.commit_id("landing") == box.seed
        assert not (box.land_dir / "alpha-latest").exists()
        assert not (box.land_dir / "promote.json").exists()
        refused = box.land("promote", expected=5)
        assert "promote is not used under [land] v55" in refused.stderr
        assert box.commit_id("main") == fixed_base
        assert box.git("ls-remote", "origin", "refs/heads/main").stdout.split()[0] == box.seed
    finally:
        os.close(fd)


def commit_request(box, name, path, contents):
    tree = box.cut(name)
    (tree / path).write_text(contents)
    box.jj("commit", "-m", name, cwd=tree)
    return tree


def initial_squash(box):
    commit_request(box, "feature", "app/a.txt", "reviewed feature\n")
    box.land("join", "feature")
    # A first squash leaves a request folder open on the zone's commits for its join; join removes the joined one, and zit removes only one whose removal failed.
    box.land("zit", "app")
    result = box.land("squash", "app", "-m", "reviewed app feature")
    verb, change, commit = result.stdout.split()
    assert verb == "squash"
    assert box.commit_id(change) == commit
    assert box.commit_id("zone/app") == commit
    assert box.jj("file", "show", "-r", change, "app/a.txt").stdout == "reviewed feature\n"
    assert box.commit_id(f"{change}-") == box.seed
    return change, commit


def test_squash_show_and_approval_cli_join_real_rework_and_content_preserving_rebase(sandbox):
    box = sandbox
    change, approved = initial_squash(box)
    whole = box.land("show", change).stdout
    assert f"Change ID: {change}" in whole
    assert "app/a.txt" in whole and "reviewed feature" in whole
    assert "app/b.txt" not in whole
    box.land("approve", change, approved)
    approval = box.land_dir / "approvals" / f"{approved}.json"
    record = json.loads(approval.read_text())
    assert record["zone"] == "app"
    assert record["commit_id"] == approved
    assert record["how"] == "review" and record["previous"] is None
    assert record["approved"]
    assert box.land("show", change, "--since-approval").stdout == ""
    unchanged = approval.read_bytes()
    assert "(unchanged)" in box.land("approve", change).stdout
    assert approval.read_bytes() == unchanged

    fix = commit_request(box, "fix", "app/b.txt", "finding fixed\n")
    box.land("join", "fix")
    # S-26: a rework refuses while a request folder sits on the squash; join removed this one.
    box.land("zit", "app")
    assert not fix.exists()
    reworked = box.land("squash", "app").stdout.split()
    assert reworked[0:2] == ["rework", change]
    current = box.commit_id(change)
    assert reworked[2] == current and current != approved
    assert box.commit_id("zone/app") == current
    assert box.jj("file", "show", "-r", change, "app/a.txt").stdout == "reviewed feature\n"
    assert box.jj("file", "show", "-r", change, "app/b.txt").stdout == "finding fixed\n"
    delta = box.land("show", change, "--since-approval").stdout
    assert "app/b.txt" in delta and "finding fixed" in delta
    assert "app/a.txt" not in delta and "reviewed feature" not in delta
    refused = box.land("approve", change, expected=3)
    assert "changed since its approval" in refused.stderr
    assert approval.read_bytes() == unchanged
    stale = box.land("approve", change, approved, expected=5)
    assert "review it again" in stale.stderr
    assert approval.read_bytes() == unchanged
    box.land("approve", change, current)
    assert json.loads((box.land_dir / "approvals" / f"{current}.json").read_text())["previous"] == approved

    # Change only the squash's base, not its own diff. S-3 must update the
    # approved commit without another explicit COMMIT and preserve change ID.
    box.jj("new", "main")
    (box.repo / "lib/l.txt").write_text("new upstream dependency\n")
    box.jj("commit", "-m", "upstream dependency")
    box.jj("bookmark", "set", "main", "-r", "@-")
    box.jj("rebase", "-s", change, "-o", "main")
    rebased = box.commit_id(change)
    assert rebased != current
    assert box.jj("file", "show", "-r", change, "lib/l.txt").stdout == "new upstream dependency\n"
    assert box.land("show", change, "--since-approval").stdout == ""
    rerecorded = box.land("approve", change)
    assert rerecorded.stdout == f"re-recorded {change} {rebased} (no change since {current})\n"
    record = json.loads((box.land_dir / "approvals" / f"{rebased}.json").read_text())
    assert (record["zone"], record["commit_id"], record["previous"], record["how"]) == (
        "app", rebased, current, "re-record",
    )
