"""A zone squash leaves an open request untouched until its later join, without divergence."""
from test_land_v55_real import (
    TeamSandbox, commit_request, pytestmark, repository_seed, sandbox,
)


def test_squash_preserves_open_request_then_joins_its_work(sandbox: TeamSandbox) -> None:
    box = sandbox
    commit_request(box, "joined", "app/a.txt", "joined before the squash\n")
    box.land("join", "joined")
    request = box.cut("still-open")
    original_working_copy = box.commit_id("@", cwd=request)

    result = box.land("squash", "app", "-m", "squash joined work past an open folder")
    verb, change, squash = result.stdout.split()
    assert verb == "squash"
    assert box.commit_id(change) == box.commit_id("zone/app") == squash
    assert box.commit_id("@", cwd=request) == original_working_copy

    (request / "app/b.txt").write_text("edited after the squash\n")
    box.jj("commit", "-m", "work continued in the open request", cwd=request)
    committed = box.jj("log", "--no-graph", "-r", "@-", "-T", "change_id", cwd=request).stdout
    box.land("join", "still-open", expected=3)
    assert box.commit_id("zone/app") == squash
    assert box.land("join", "still-open").stdout == "joined still-open: zone/app\n"

    # A successful join removes the request's folder; what follows reads the repository.
    assert not request.exists()
    # The join moved zone/app to the request's committed work, not to its empty working copy.
    assert box.jj("log", "--no-graph", "-r", "zone/app", "-T", "change_id").stdout == committed
    assert box.jj("log", "--no-graph", "-r", f"{squash} & ::zone/app", "-T", "commit_id").stdout == squash
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "joined before the squash\n"
    assert box.jj("file", "show", "-r", "zone/app", "app/b.txt").stdout == "edited after the squash\n"
    assert box.jj("log", "--no-graph", "-r", "divergent()", "-T", "commit_id").stdout == ""
