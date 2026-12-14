"""A set gates only squashes containing its bound requests."""
import importlib
import json

sets_setup = importlib.import_module("land-v55-sets-setup")
sandbox = sets_setup.sandbox
cl = sets_setup.cl
pytestmark = sets_setup.pytestmark


def test_unrelated_squash_lands_without_set(sandbox, ccwuji_sandbox, monkeypatch):
    monkeypatch.setattr(cl, "jin2_proven", lambda folder, tip: {"exit": 0})
    box = sandbox
    _, command, ccwuji, _ = ccwuji_sandbox
    for key, value in box.env.items():
        monkeypatch.setenv(key, value)
    team = cl.Team(box.manifest, create=True)
    cl.ensure_ccwuji_repo(team)
    base = command(box.repo, "git", "rev-parse", "main")
    for zone in ("app", "lib"):
        box.git("branch", f"zone/{zone}", "main")
    (team.dir / cl.SETS_FILE).write_text(json.dumps({"pair": {
        "members": [{"zone": "lib", "wo": "r-lib"}, {"zone": "app", "wo": "r-app"}],
        "named": "2025-12-01T00:00:00+00:00", "squashed": {}, "g4": {}}}))
    request = box.root / "request-other"
    ccwuji(box.repo, "folder", "request", "app", "r-other", str(request), "--paths", "app", "--actor", "test")
    (request / "app/a.txt").write_text("unrelated work\n")
    ccwuji(request, "save", "unrelated work")
    ccwuji(request, "join")
    squash = ccwuji(box.repo, "squash", "app", "--message=unrelated change", "--actor", "test")
    change = squash["change_id"]
    cl.record_positions(team, {"refs/heads/main": base, "refs/heads/integration": base}, "test")
    box.land("approve", change, squash["commit"])
    box.land("land-change", change)
    record = json.loads((team.dir / cl.LANDING_FILE).read_text())
    assert (record["change_id"], record.get("batch")) == (change, None)
