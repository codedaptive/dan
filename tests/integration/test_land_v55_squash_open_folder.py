"""Land's squash/join/publish commands joined to shared's real jj workspace operations."""
from test_land_v55_real import (
    TeamSandbox, commit_request, initial_squash, pytestmark, repository_seed, sandbox,
)


def test_squash_preserves_open_request_then_joins_its_work(sandbox: TeamSandbox) -> None:
    box = sandbox
    commit_request(box, "joined", "app/a.txt", "joined before the squash\n")
    box.land("join", "joined")
    original_commit = box.commit_id("zone/app")
    original_change = box.jj("log", "--no-graph", "-r", "zone/app", "-T", "change_id").stdout
    request = commit_request(box, "still-open", "app/open.txt", "not joined yet\n")
    original_working_copy = box.commit_id("@", cwd=request)
    original_request_commit = box.commit_id("@-", cwd=request)

    result = box.land("squash", "app", "-m", "squash joined work past an open folder")
    verb, change, squash = result.stdout.split()
    assert verb == "squash"
    assert box.commit_id(change) == box.commit_id("zone/app") == squash
    assert box.commit_id("@", cwd=request) == original_working_copy
    assert box.commit_id("@-", cwd=request) == original_request_commit
    assert box.commit_id(f"change_id({original_change})") == original_commit
    assert box.jj("file", "show", "-r", change, "app/a.txt").stdout == "joined before the squash\n"
    assert box.jj("file", "show", "-r", change, "app/b.txt").stdout == "second app file\n"
    assert "app/open.txt" not in box.jj("file", "list", "-r", change).stdout.splitlines()

    (request / "app/b.txt").write_text("edited after the squash\n")
    box.jj("commit", "-m", "work continued in the open request", cwd=request)
    committed = box.jj("log", "--no-graph", "-r", "@-", "-T", "change_id", cwd=request).stdout
    box.land("join", "still-open", expected=3)
    assert box.commit_id("zone/app") == squash
    assert box.land("join", "still-open").stdout == "joined still-open: zone/app\n"

    assert not request.exists()
    assert box.jj("log", "--no-graph", "-r", "zone/app", "-T", "change_id").stdout == committed
    assert box.jj("log", "--no-graph", "-r", f"{squash} & ::zone/app", "-T", "commit_id").stdout == squash
    assert box.jj("log", "--no-graph", "-r", "divergent()", "-T", "commit_id").stdout == ""
    assert box.jj("log", "--no-graph", "-r", f"present(change_id({original_change}))", "-T", "commit_id").stdout == ""
    assert box.jj("log", "--no-graph", "-r", f"({change}..zone/app) & empty()", "-T", "commit_id").stdout == ""

    reworked = box.land("squash", "app", "-m", "fold the later joined work")
    verb, reworked_change, reworked_commit = reworked.stdout.split()
    assert (verb, reworked_change) == ("rework", change)
    assert box.commit_id("zone/app") == reworked_commit
    assert box.jj("log", "--no-graph", "-r", f"present(change_id({original_change}))", "-T", "commit_id").stdout == ""
    for path, contents in (
        ("app/a.txt", "joined before the squash\n"),
        ("app/b.txt", "edited after the squash\n"),
        ("app/open.txt", "not joined yet\n"),
    ):
        assert box.jj("file", "show", "-r", change, path).stdout == contents
    assert box.jj("log", "--no-graph", "-r", "divergent()", "-T", "commit_id").stdout == ""


def test_rework_waits_for_request_on_squash_without_moving_it(sandbox: TeamSandbox) -> None:
    box = sandbox
    change, squash = initial_squash(box)
    request = box.cut("on-squash")
    working_copy = box.commit_id("@", cwd=request)

    refused = box.land("squash", "app", "-m", "relabel the squash", expected=3)

    assert "rwt-on-squash" in refused.stderr
    assert "squash out" in refused.stderr
    assert box.commit_id(change) == box.commit_id("zone/app") == squash
    assert box.commit_id("@", cwd=request) == working_copy
    assert request.is_dir()


def test_publish_moves_zone_while_request_stays_on_originals(sandbox: TeamSandbox) -> None:
    box = sandbox
    commit_request(box, "joined", "app/a.txt", "app joined work\n")
    box.land("join", "joined")
    original_commit = box.commit_id("zone/app")
    original_change = box.jj("log", "--no-graph", "-r", "zone/app", "-T", "change_id").stdout
    request = box.cut("old-origin")
    working_copy = box.commit_id("@", cwd=request)
    _, app_change, app_squash = box.land("squash", "app", "-m", "app pending squash").stdout.split()

    box.land("wo-cut", "lib", "publish-lib")
    library = box.team / "wo/lib/publish-lib"
    (library / "lib/l.txt").write_text("published library work\n")
    box.jj("commit", "-m", "library work", cwd=library)
    box.land("join", "publish-lib")
    _, lib_change, lib_squash = box.land("squash", "lib", "-m", "publish library").stdout.split()
    box.land("approve", lib_change, lib_squash)
    box.land("land-change", lib_change)
    assert box.git("rev-parse", "main").stdout.strip() == box.seed

    box.land("land-verdict", lib_change, "pass")

    published = box.git("rev-parse", "main").stdout.strip()
    assert published != box.seed
    assert box.git("show", "main:lib/l.txt").stdout == "published library work\n"
    assert box.commit_id("zone/app-") == published
    assert box.commit_id(app_change) == box.commit_id("zone/app") != app_squash
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "app joined work\n"
    assert box.jj("file", "show", "-r", "zone/app", "lib/l.txt").stdout == "published library work\n"
    assert request.is_dir()
    assert box.commit_id("@", cwd=request) == working_copy
    assert box.commit_id("@-", cwd=request) == original_commit
    assert box.commit_id(f"change_id({original_change})") == original_commit
    assert (request / "lib/l.txt").read_text() == "dependency\n"
    assert box.jj("log", "--no-graph", "-r", "divergent()", "-T", "commit_id").stdout == ""
