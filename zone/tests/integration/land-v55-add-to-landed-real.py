"""Adding approved squashes to a waiting batch on real ccwuji."""
import importlib
import json
import os

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_add_landed_real", run=None)
no_seat = importlib.import_module("land-v55-setup").no_seat
pytestmark = [pytest.mark.usefixtures("no_seat"),
              pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")]


def invoke(manifest, *args):
    try:
        result = cl.main([str(manifest), *args])
    except SystemExit as exc:
        return exc.code
    return 0 if result is None else result


@pytest.mark.parametrize("case", ["A", "B", "C", "D"])
def test_add_to_waiting_batch(ccwuji_sandbox, tmp_path, monkeypatch, case):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    zones = ("a", "b", "c", "d", "docs")
    repo = make_repo("Test", zones, ("integration", *(f"zone/{z}" for z in zones)), remote="remote.git")
    command(repo, "git", "config", "user.name", "Test")
    command(repo, "git", "config", "user.email", "test@example.invalid")
    (repo / "docs/A_SPEC.md").write_text("---\nversion: 1.0.0\n---\n# A\n")
    command(repo, "git", "add", "docs/A_SPEC.md")
    command(repo, "git", "commit", "-m", "governed document")
    for branch in ("integration", *(f"zone/{z}" for z in zones)):
        command(repo, "git", "branch", "-f", branch, "main")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\nbase = "main"\n'
                        + ''.join(f'[[lanes]]\nname = "{z}"\npath = "{z}"\ntest = "echo integration-{z}"\n'
                                  for z in zones)
                        + '[land]\nv55 = true\nhistory = "ccwuji"\nseed_index = false\nnotify = "true"\n'
                          '[land.docs]\nenabled = true\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest, create=True)
    cl.ensure_ccwuji_repo(team)
    (team.root / "zwt").mkdir(parents=True, exist_ok=True)
    for zone in zones:
        ccwuji(repo, "folder", "zone", zone, str(team.root / "zwt" / zone), "--actor", "test")

    request = tmp_path / "request-docs"
    ccwuji(repo, "folder", "request", "docs", "r-docs", str(request), "--paths", "docs", "--actor", "test")
    with (request / "docs/A_SPEC.md").open("a") as doc:
        doc.write("published change\n")
    ccwuji(request, "save", "change docs")
    ccwuji(request, "join")
    published = ccwuji(repo, "squash", "docs", "--message=change docs\n\nDoc-Level: minor", "--actor", "test")
    ccwuji(repo, "evidence", "add", "approval", published["commit"], "--actor", "test")
    ccwuji(repo, "land", published["commit"], "--actor", "test")
    ccwuji(repo, "evidence", "add", "g7-passed", command(repo, "git", "rev-parse", "integration"), "--actor", "test")
    ccwuji(repo, "publish", "--no-push", "--actor", "codeteam-land")
    base = command(repo, "git", "rev-parse", "main")
    (team.dir / cl.PUBLISHED_FILE).write_text(json.dumps({"change_id": published["change_id"], "zone": "docs",
        "time": "2026-01-01T00:00:00Z", "commit": base, "landed": published["commit"]}) + "\n")
    cl.record_positions(team, {"refs/heads/main": base, "refs/heads/integration": base}, "test")

    squashes = {}
    for zone in ("a", "b"):
        request = tmp_path / f"request-{zone}"
        ccwuji(repo, "folder", "request", zone, f"r-{zone}", str(request), "--paths", zone, "--actor", "test")
        (request / zone / "file").write_text(f"{zone} work\n")
        ccwuji(request, "save", f"{zone} work")
        ccwuji(request, "join")
        squashes[zone] = ccwuji(repo, "squash", zone, f"--message=change {zone}", "--actor", "test")
        assert invoke(manifest, "approve", squashes[zone]["change_id"], squashes[zone]["commit"]) == 0
    assert invoke(manifest, "land-change", "--all") == 0
    landing = team.dir / cl.LANDING_FILE
    before = json.loads(landing.read_text())
    stamps = team.dir / cl.STAMPS_FILE
    stamp_before = stamps.read_bytes()
    assert len(stamp_before.splitlines()) == 1
    tip_before = command(repo, "git", "rev-parse", "integration")

    added_zones = ("c", "d") if case == "D" else ("c",)
    for zone in added_zones:
        request = tmp_path / f"request-{zone}"
        ccwuji(repo, "folder", "request", zone, f"r-{zone}", str(request), "--paths", zone, "--actor", "test")
        (request / zone / "file").write_text(f"{zone} work\n")
        ccwuji(request, "save", f"{zone} work")
        ccwuji(request, "join")
        squashes[zone] = ccwuji(repo, "squash", zone, f"--message=change {zone}", "--actor", "test")
    if case == "D":
        (team.dir / cl.SETS_FILE).write_text(json.dumps({"pair": {
            "members": [{"zone": "d", "wo": "r-d"}, {"zone": "c", "wo": "r-c"}],
            "named": "2025-12-01T00:00:00+00:00", "squashed": {}, "g4": {}}}))
    for zone in added_zones:
        assert invoke(manifest, "approve", squashes[zone]["change_id"], squashes[zone]["commit"]) == 0
    if case == "B":
        before["g7_started"] = "2026-01-01T00:00:00+00:00"
        landing.write_text(json.dumps(before))
        written = landing.read_bytes()
        assert invoke(manifest, "land-change", "--all") == 5
        assert landing.read_bytes() == written
        assert command(repo, "git", "rev-parse", "integration") == tip_before
        return

    assert invoke(manifest, "land-change", "--all") == 0
    record = json.loads(landing.read_text())
    if case == "C":
        written = landing.read_bytes()
        assert invoke(manifest, "land-verdict", "pass") == 5
        assert landing.read_bytes() == written
        assert command(repo, "git", "rev-parse", "main") == base
        return
    expected = ("a", "b", "d", "c") if case == "D" else ("a", "b", "c")
    assert [m["change_id"] for m in record["batch"]] == [squashes[z]["change_id"] for z in expected]
    assert record["batch"][:2] == before["batch"]
    assert (record["base"], record["time"]) == (before["base"], before["time"])
    assert record["added"]
    assert set(record["changed"]) >= {f"{z}/file" for z in expected}
    assert "integration-c" in json.dumps(record["g7"])
    assert stamps.read_bytes() == stamp_before
    messages = command(repo, "git", "log", "--format=%B", f"{base}..integration")
    assert messages.count("Docs-Stamp-Covers:") == 1
