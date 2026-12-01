"""Landing sets through the CLI and a disposable real jj repository."""
import importlib
import json
import shlex
import subprocess
import sys

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
ccjin_setup = importlib.import_module("land-v55-g4-ccjin-setup")
repository_seed = sets_setup.repository_seed
sandbox = sets_setup.sandbox
pytestmark = sets_setup.pytestmark
prepared = importlib.import_module("land-v55-sets-squashed").landing_prepared


@pytest.mark.parametrize("case", ["whole", "partial", "named"], ids=["ordered", "unapproved-partner", "named-alone"])
def test_land_change_set(prepared, case):
    box, changes = prepared
    box.land("approve", *changes["app"])
    if case == "whole":
        box.land("approve", *changes["lib"])
    before = box.git("rev-parse", "integration").stdout.strip()
    if case == "named":
        result = box.land("land-change", changes["app"][0], expected=2)
        assert "the set lands whole: land-change --all" in result.stderr
        assert box.git("rev-parse", "integration").stdout.strip() == before
        return
    result = box.land("land-change", "--all")
    if case == "partial":
        assert "nothing to land: no approved squash waits" in result.stdout
        assert box.git("rev-parse", "integration").stdout.strip() == before
        assert not (box.land_dir / "v55-landing.json").exists()
        return
    members = json.loads((box.land_dir / "v55-landing.json").read_text())["batch"]
    assert [m["zone"] for m in members] == ["lib", "app"]
    assert [m["change_id"] for m in members] == [changes["lib"][0], changes["app"][0]]
    assert [m["v55_set"] for m in members] == ["S", "S"]
    assert box.git("rev-parse", f'{members[0]["position"]}^1').stdout.strip() == before
    assert box.git("rev-parse", f'{members[1]["position"]}^1').stdout.strip() == members[0]["position"]
    assert box.git("rev-parse", "integration").stdout.strip() == members[1]["position"]
    assert box.git("show", "integration:lib/l.txt").stdout == "lib work\n"
    assert box.git("show", "integration:app/a.txt").stdout == "app work\n"


def test_conflict_returns_whole_set_and_lands_other_squash(prepared):
    box, changes = prepared
    box.jj("new", box.seed)
    (box.repo / "app/a.txt").write_text("integration competing edit\n")
    box.jj("commit", "-m", "integration side")
    box.jj("bookmark", "set", "integration", "-r", "@-")
    box.land("accept-positions")
    before = box.git("rev-parse", "integration").stdout.strip()
    for zone in ("lib", "app", "web"):
        box.land("approve", *changes[zone])
    result = box.land("land-change", "--all")
    assert f'conflicted {changes["app"][0]}: back to zone/app' in result.stdout
    assert any(changes["lib"][0] in line and "zone/lib" in line for line in result.stdout.splitlines())
    record = json.loads((box.land_dir / "v55-landing.json").read_text())
    members = record.get("batch", [record])
    assert [m["change_id"] for m in members] == [changes["web"][0]]
    assert box.git("rev-parse", "integration^1").stdout.strip() == before
    assert box.git("show", "integration:app/a.txt").stdout == "integration competing edit\n"
    assert box.git("show", "integration:lib/l.txt").stdout == "dependency\n"
    assert box.git("show", "integration:other/hidden.txt").stdout == "web work\n"


def test_failed_verdict_returns_whole_set_without_publishing(prepared):
    box, changes = prepared
    for zone in ("lib", "app"):
        box.land("approve", *changes[zone])
    base = box.git("rev-parse", "main").stdout.strip()
    box.land("land-change", "--all")
    members = json.loads((box.land_dir / "v55-landing.json").read_text())["batch"]
    assert [m["change_id"] for m in members] == [changes["lib"][0], changes["app"][0]]
    result = box.land("land-verdict", "fail", "--failure", "lib/l.txt:1 broke")
    for zone in ("lib", "app"):
        assert any(line.startswith(f'failed {changes[zone][0]}:') and f"zone/{zone}" in line
                   for line in result.stdout.splitlines())
    assert box.git("rev-parse", "integration").stdout.strip() == base
    assert box.git("rev-parse", "main").stdout.strip() == base
    assert box.git("show", "main:lib/l.txt").stdout == "dependency\n"
    assert box.git("show", "main:app/a.txt").stdout == "app seed\n"
    assert not (box.land_dir / "v55-landing.json").exists()


@pytest.mark.parametrize("case", ["ready", "stale", "no-builder", "with-fix", "rerecord-moved", "rerecord-unchanged"])
def test_approve_ready_notification(prepared, monkeypatch, case):
    box, changes = prepared
    log = box.root / "notices.jsonl"
    sink = box.root / "notice.py"
    sink.write_text('import json, sys\nwith open(sys.argv[1], "a") as f: f.write(json.dumps(sys.argv[2:]) + "\\n")\n')
    template = f'{shlex.quote(sys.executable)} {shlex.quote(str(sink))} {shlex.quote(str(log))} {{to}} {{kind}} {{text}}'
    manifest = box.manifest.read_text().replace('notify = "true"', f'notify = {json.dumps(template)}', 1)
    if case != "no-builder":
        manifest = manifest.replace('[land]\n', '[[assistants]]\nname = "Builder"\nagent = "integration-builder"\n[land]\n')
    box.manifest.write_text(manifest)
    processes = []
    popen = subprocess.Popen
    def track(*args, **kwargs):
        process = popen(*args, **kwargs)
        if kwargs.get("shell"):
            processes.append(process)
        return process
    monkeypatch.setattr(subprocess, "Popen", track)
    change, commit = changes["app"]
    if case in ("rerecord-moved", "rerecord-unchanged"):
        box.land("approve", change, commit)
        for process in processes:
            process.wait()
        processes.clear()
        log.write_text("")
    if case == "rerecord-moved":
        box.jj("new", "main")
        (box.repo / "other/hidden.txt").write_text("new base\n")
        box.jj("commit", "-m", "new base")
        box.jj("rebase", "-r", change, "-d", "@-")
        commit = box.commit_id(change)
    if case == "with-fix":
        box.jj("new", commit)
        (box.repo / "app/a.txt").write_text("review fix\n")
        box.jj("commit", "-m", "review fix")
        box.land("approve", change, commit, "--with-fix", box.commit_id("@-"))
    elif case.startswith("rerecord-"):
        box.land("approve", change)
    else:
        box.land("approve", change, "stale" if case == "stale" else commit, expected=5 if case == "stale" else 0)
    if case != "stale":
        approval = json.loads((box.land_dir / "approvals" / f"{commit}.json").read_text())
        assert (approval["zone"], approval["commit_id"]) == ("app", commit)
    for process in processes:
        process.wait()
    notices = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
    if case in ("stale", "no-builder", "rerecord-unchanged"):
        assert notices == []
    else:
        assert len(notices) == 1
        to, kind, text = notices[0]
        assert (to, kind) == ("Builder", "READY")
        assert all(token in text for token in ("zone/app", change, commit))


@pytest.mark.parametrize("case", ["single", "batch", "invalid", "non-ccjin", "comment-only"])
def test_land_change_g6_records(prepared, sandbox, case):
    box, changes = prepared
    if case == "comment-only":
        box = sandbox
        tree = box.cut("docs-change")
        (tree / "app/notes.md").write_text("# Notes\n")
        box.jj("commit", "-m", "documentation", cwd=tree)
        box.land("join", "docs-change")
        _, change, commit = box.land("squash", "app", "-m", "documentation").stdout.split()
        changes = {"app": (change, commit)}
    log = ccjin_setup.configure_proven(box, case)
    if case != "non-ccjin":
        box.manifest.write_text(box.manifest.read_text().replace('root_files = ["README.md"]',
                                                                'root_files = ["README.md", "jin.toml"]'))
    zones = ("lib", "app") if case == "batch" else ("app",) if case == "comment-only" else ("web",)
    for zone in zones:
        box.land("approve", *changes[zone])
    box.land("land-change", "--all" if case == "batch" else changes[zones[0]][0])
    if case == "comment-only":
        rows = [json.loads(line) for line in (box.land_dir / "v55-published.jsonl").read_text().splitlines()]
        assert len(rows) == 1
        published = box.commit_id("main")
        calls = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
        assert calls.count(["proven", published, "--json"]) == 1
        assert "g8" in rows[0]
        assert rows[0]["commit"] == rows[0]["g8"]["commit"] == published
        assert rows[0]["g8"]["exit"] == 6
        assert rows[0]["g8"]["checks"] == [
            {"check": "i", "kind": "test", "level": "integration", "verdict": "proven", "receipt": "2884a7a6bc875e1b"},
            {"check": "u", "kind": "", "level": None, "verdict": "unproven", "receipt": None},
        ]
        return
    record = json.loads((box.land_dir / "v55-landing.json").read_text())
    members = record.get("batch", [record])
    if case == "non-ccjin":
        assert all("g6" not in member for member in members)
        assert not log.exists()
        return
    calls = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
    assert [call for call in calls if call[0] == "proven"] == [["proven", changes[zone][1], "--json"] for zone in zones]
    for zone, member in zip(zones, members):
        assert "g6" in member
        g6 = member["g6"]
        assert (g6["commit"], g6["exit"]) == (changes[zone][1], 2 if case == "invalid" else 6)
        if case == "invalid":
            assert "not-json" in g6["error"] and "\n" not in g6["error"]
        else:
            assert g6["checks"] == [
                {"check": "i", "kind": "test", "level": "integration", "verdict": "proven", "receipt": "2884a7a6bc875e1b"},
                {"check": "u", "kind": "", "level": None, "verdict": "unproven", "receipt": None},
            ]


@pytest.mark.parametrize("case", ["single", "batch", "invalid", "non-ccjin"])
def test_land_verdict_g8_records(prepared, monkeypatch, case):
    box, changes = prepared
    notices_path = box.root / "review-notices.jsonl"
    sink = box.root / "review-notice.py"
    sink.write_text('import json, sys\nwith open(sys.argv[1], "a") as f: f.write(json.dumps(sys.argv[2:]) + "\\n")\n')
    template = f'{shlex.quote(sys.executable)} {shlex.quote(str(sink))} {shlex.quote(str(notices_path))} {{to}} {{kind}} {{text}}'
    manifest = box.manifest.read_text().replace('notify = "true"', f'notify = {json.dumps(template)}', 1)
    box.manifest.write_text(manifest.replace('[land]\n', '[[assistants]]\nname = "Nagatha"\nagent = "integration-builder"\n[land]\n'))
    processes = []
    popen = subprocess.Popen
    def track(*args, **kwargs):
        process = popen(*args, **kwargs)
        if kwargs.get("shell"):
            processes.append(process)
        return process
    monkeypatch.setattr(subprocess, "Popen", track)
    log = ccjin_setup.configure_proven(box, case)
    if case != "non-ccjin":
        box.manifest.write_text(box.manifest.read_text().replace('root_files = ["README.md"]',
                                                                'root_files = ["README.md", "jin.toml"]'))
    zones = ("lib", "app") if case == "batch" else ("web",)
    for zone in zones:
        box.land("approve", *changes[zone])
    box.land("land-change", "--all" if case == "batch" else changes["web"][0])
    record = json.loads((box.land_dir / "v55-landing.json").read_text())
    members = record.get("batch", [record])
    integration = box.commit_id("integration")
    box.land("land-verdict", "pass")
    for process in processes:
        process.wait()
    reviews = [json.loads(line) for line in notices_path.read_text().splitlines()
               if "REVIEW " in line] if notices_path.exists() else []
    assert len(reviews) == len(zones)
    assert all(("--receipt" in text) == (case != "non-ccjin") for _, _, text in reviews)
    assert box.commit_id("main") == integration
    rows = [json.loads(line) for line in (box.land_dir / "v55-published.jsonl").read_text().splitlines()]
    assert len(rows) == len(zones)
    if case == "non-ccjin":
        assert all("g8" not in row for row in rows)
        assert not log.exists()
        return
    calls = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
    assert calls.count(["proven", integration, "--json"]) == 1
    for member, row in zip(members, rows):
        assert "g8" in row
        g8 = row["g8"]
        assert row["commit"] == g8["commit"] == integration
        assert (g8["commit"], g8["exit"]) == (integration, 2 if case == "invalid" else 6)
        if case == "invalid":
            assert "not-json" in g8["error"] and "\n" not in g8["error"]
        else:
            assert g8["checks"] == [
                {"check": "i", "kind": "test", "level": "integration", "verdict": "proven", "receipt": "2884a7a6bc875e1b"},
                {"check": "u", "kind": "", "level": None, "verdict": "unproven", "receipt": None},
            ]
        assert row["g6"] == member["g6"]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
