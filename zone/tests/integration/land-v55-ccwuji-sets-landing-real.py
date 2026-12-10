"""A named set lands and returns or publishes as a unit on real ccwuji."""
import importlib
import json

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
sandbox = sets_setup.sandbox
cl = sets_setup.cl
pytestmark = sets_setup.pytestmark


@pytest.mark.parametrize("case", ["batch", "failure", "hold", "publish"])
def test_named_set_landing(sandbox, ccwuji_sandbox, monkeypatch, case):
    box = sandbox
    _, command, ccwuji, _ = ccwuji_sandbox
    for key, value in box.env.items():
        monkeypatch.setenv(key, value)
    team = cl.Team(box.manifest, create=True)
    cl.ensure_ccwuji_repo(team)
    base = command(box.repo, "git", "rev-parse", "main")
    for zone in ("app", "lib"):
        box.git("branch", f"zone/{zone}", "main")
    for zone, path in [("app", "app/a.txt"), ("lib", "lib/l.txt")]:
        request = box.root / f"request-{zone}"
        ccwuji(box.repo, "folder", "request", zone, f"r-{zone}", str(request), "--paths", zone, "--actor", "test")
        (request / path).write_text(f"{zone} work\n")
        ccwuji(request, "save", f"{zone} work")
        ccwuji(request, "join")
    sets = team.dir / cl.SETS_FILE
    sets.write_text(json.dumps({"pair": {
        "members": [{"zone": "lib", "wo": "r-lib"}, {"zone": "app", "wo": "r-app"}],
        "named": "2025-12-01T00:00:00+00:00", "squashed": {}, "g4": {}}}))
    squashes = {zone: ccwuji(box.repo, "squash", zone, f"--message=change {zone}", "--actor", "test")
                for zone in ("app", "lib")}
    app, lib = squashes["app"]["change_id"], squashes["lib"]["change_id"]
    cl.record_positions(team, {"refs/heads/main": base, "refs/heads/integration": base}, "test")
    box.land("approve", app, squashes["app"]["commit"])
    landing = team.dir / cl.LANDING_FILE
    if case == "batch":
        box.land("land-change", "--all")
        assert not landing.exists()
        assert command(box.repo, "git", "rev-parse", "integration") == base
    box.land("approve", lib, squashes["lib"]["commit"])
    if case == "hold":
        box.land("land-hold", app, "--because", "x")
        box.land("land-change", "--all")
        assert not landing.exists()
        refused = box.land("land-change", lib, expected=5)
        assert app in refused.stdout + refused.stderr
        box.land("land-hold", app, "--release")
    box.land("land-change", "--all")
    record = json.loads(landing.read_text())
    assert [member["change_id"] for member in record["batch"]] == [lib, app]
    if case == "failure":
        record["g7_failures"] = [{"step": "tests app", "check": None, "tests": ["app/a.txt:1 boom"]}]
        landing.write_text(json.dumps(record))
        result = box.land("land-verdict", "fail", "--failure", "app/a.txt:1 boom")
        assert command(box.repo, "git", "rev-parse", "integration") == base
        assert lib in result.stdout and "zone/lib" in result.stdout
        assert cl.approval_record(team, "app", squashes["app"]["commit"]) is None
    elif case == "publish":
        result = box.land("land-verdict", "pass")
        assert "pair" in result.stdout and "ended" in result.stdout
        assert "pair" not in json.loads(sets.read_text())
        assert command(box.repo, "git", "show", "main:app/a.txt") == "app work"
        assert command(box.repo, "git", "show", "main:lib/l.txt") == "lib work"
