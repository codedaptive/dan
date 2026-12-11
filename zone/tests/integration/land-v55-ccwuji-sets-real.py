"""Landing sets and partner cuts using real ccwuji folders."""
import importlib
import json

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
sandbox = sets_setup.sandbox
pytestmark = sets_setup.pytestmark
cl = sets_setup.cl


@pytest.mark.parametrize("conflict", [False, True], ids=["cut-with", "cut-conflict"])
def test_cmd_wo_cut(sandbox, monkeypatch, conflict):
    box = sandbox
    if conflict:
        z = box.cut("Z")
        (z / "app/a.txt").write_text("zone work\n")
        box.run(["ccwuji", "save", "zone work", "--json"], cwd=z)
        box.run(["ccwuji", "join", "--json"], cwd=z)
    box.land("wo-cut", "lib", "L", "--goal", "goal", "--done", "done")
    lib = box.team / "wo/lib/L"
    (lib / "lib/l.txt").write_text("lib work\n")
    if conflict:
        box.run(["ccwuji", "need", "app", "--json"], cwd=lib)
        (lib / "app/a.txt").write_text("partner work\n")
    box.run(["ccwuji", "save", "partner work", "--json"], cwd=lib)
    wo = "A2" if conflict else "A"
    result = box.land("wo-cut", "app", wo, "--goal", "goal", "--done", "done", "--with", "lib/L",
                      expected=3 if conflict else 0)
    monkeypatch.setenv("CODETEAM_MANIFEST", str(box.manifest))
    team = cl.Team(box.manifest)
    folder = box.team / "wo" / "app" / wo
    if conflict:
        assert "app/a.txt" in result.stderr
        assert not folder.exists()
        assert not team.wo_file(wo).exists()
    else:
        assert (folder / "lib/l.txt").read_text() == "lib work\n"
        assert cl.request_partners(team, "app", "A") == ["lib/L"]


@pytest.mark.parametrize("conflict,held", [(False, False), (False, True), (True, False)],
                         ids=["end-clean", "end-held", "end-conflict"])
def test_cmd_set(sandbox, monkeypatch, conflict, held):
    box = sandbox
    box.land("wo-cut", "lib", "L", "--goal", "goal", "--done", "done")
    lib = box.team / "wo/lib/L"
    (lib / "lib/l.txt").write_text("lib work\n")
    box.run(["ccwuji", "save", "lib work", "--json"], cwd=lib)
    app = box.cut("A", "--with", "lib/L")
    box.land("set", "S", "app:A", "lib:L")
    (app / ("lib/l.txt" if conflict else "app/a.txt")).write_text("app work\n")
    box.run(["ccwuji", "save", "app work", "--json"], cwd=app)
    monkeypatch.setenv("CODETEAM_MANIFEST", str(box.manifest))
    team = cl.Team(box.manifest)
    if held:
        record = json.loads(team.wo_file("A").read_text())
        record["held"] = True
        team.wo_file("A").write_text(json.dumps(record))
    result = box.land("set", "S", "--end", expected=3 if conflict else 0)
    assert cl.request_partners(team, "app", "A") == (["lib/L"] if conflict else [])
    if conflict:
        assert any("A" in line and str(app) in line for line in result.stdout.splitlines())
    else:
        assert "set S: ended" in result.stdout.splitlines()
    assert "S" not in json.loads((team.dir / cl.SETS_FILE).read_text())
