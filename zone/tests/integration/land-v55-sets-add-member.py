"""A set's membership changes refresh its requests: a new member invalidates G4, and a departed partner's commits
stay out of the own zone."""
import importlib
import json
import os
import shlex
import shutil

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
repository_seed = sets_setup.repository_seed
sandbox = sets_setup.sandbox
pytestmark = sets_setup.pytestmark


def test_add_member_refreshes_joined_request_and_g4(sandbox):
    box = sandbox
    box.manifest.write_text(box.manifest.read_text().replace(
        '[land]\n', '[[lanes]]\nname = "other"\npath = "other"\n[land]\n',
    ))
    probe, receipt = box.root / "zit-probe.py", box.root / "zit-ran"
    probe.write_text("import pathlib, sys\npathlib.Path(sys.argv[1]).write_text('passed')\n")
    with box.manifest.open("a") as manifest:
        manifest.write(f"test = {json.dumps(shlex.join(['python3', str(probe), str(receipt)]))}\n")
    box.cut("bootstrap")
    box.land("folder-remove", "bootstrap")
    box.land("wo-cut", "other", "other-bootstrap")
    box.land("folder-remove", "other-bootstrap")
    box.land("wo-cut", "lib", "lib-change")
    lib_tree = box.team / "wo/lib/lib-change"
    (lib_tree / "lib/l.txt").write_text("updated library\n")
    box.jj("commit", "-m", "library change", cwd=lib_tree)
    box.land("join", "lib-change")
    box.land("set", "S", "lib:wl", "app:wa")
    tree = box.cut("wa")
    (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    box.land("join", "wa", expected=3)
    box.land("join", "wa")
    tree = box.cut("wa")
    (tree / "app/b.txt").write_text("later application change\n")
    box.land("zit", "app")
    assert receipt.read_text() == "passed"
    app, lib, other = (box.commit_id(f"zone/{zone}") for zone in ("app", "lib", "other"))
    box.land("wo-cut", "other", "wo")

    box.land("set", "S", "lib:wl", "app:wa", "other:wo")
    new_member = box.record("wo")
    assert new_member["v55_set"] == "S"
    assert new_member["partners"] == ["lib", "app"]
    assert new_member["merge_parents"] == [other, lib, app]
    record = box.record("wa")
    assert record["partners"] == ["lib", "other"]
    assert len(record["merge_parents"]) == 3
    assert record["merge_parents"][-1] == other
    held = box.land("squash", "app", "-m", "x", expected=3)
    assert "a partner zone moved since G4" in held.stderr
    assert box.commit_id("zone/app") == app

    box.jj("commit", "-m", "later application change", cwd=tree)
    moved = box.land("join", "wa", expected=3)
    assert moved.stdout.startswith("moved wa:")
    request = box.commit_id('description(substring:"later application change") & ::@', cwd=tree)
    parents = box.jj("log", "--no-graph", "-r", "@", "-T",
                     'parents.map(|c| c.commit_id()).join(" ")', cwd=tree).stdout.split()
    assert parents == [request, lib, other]


def test_join_after_partner_departure_excludes_its_commits(sandbox):
    box = sandbox
    box.manifest.write_text(box.manifest.read_text().replace(
        '[land]\n', '[[lanes]]\nname = "other"\npath = "other"\n[land]\n',
    ))
    box.cut("bootstrap")
    box.land("folder-remove", "bootstrap")
    box.land("wo-cut", "lib", "lib-bootstrap")
    box.land("folder-remove", "lib-bootstrap")
    box.land("wo-cut", "other", "other-change")
    other_tree = box.team / "wo/other/other-change"
    (other_tree / "other/hidden.txt").write_text("other zone change\n")
    box.jj("commit", "-m", "other zone change", cwd=other_tree)
    box.land("join", "other-change")
    other = box.commit_id("zone/other")
    assert box.jj("log", "--no-graph", "-r", f"{other} & ::zone/app").stdout == ""

    box.land("set", "S", "lib:wl", "app:wa", "other:wo")
    tree = box.cut("wa")
    (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    box.land("set", "S", "lib:wl", "app:wa")
    box.land("join", "wa", expected=3)
    box.land("join", "wa")

    assert box.jj("log", "--no-graph", "-r", f"{other} & ::zone/app").stdout == ""
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "application change\n"
    assert box.commit_id("zone/other") == other


@pytest.mark.parametrize("wo, member", [("wa", True), ("extra", True), ("outside", False)])
def test_set_restamps_all_member_zone_requests(sandbox, wo, member):
    box = sandbox
    box.manifest.write_text(box.manifest.read_text().replace(
        '[land]\n', '[[lanes]]\nname = "other"\npath = "other"\n[land]\n',
    ))
    box.cut("wa")
    box.cut("extra")
    box.land("wo-cut", "lib", "wl")
    box.land("wo-cut", "other", "outside")
    app, lib = box.commit_id("zone/app"), box.commit_id("zone/lib")
    box.land("set", "S", "lib:wl", "app:wa")
    record = box.record(wo)
    if member:
        assert record.get("v55_set") == "S"
        assert record["partners"] == ["lib"]
        assert record["merge_parents"] == [app, lib]
    else:
        assert not {"v55_set", "partners", "merge_parents"} & record.keys()


def test_set_restamp_covers_partner_tip_files(sandbox):
    box = sandbox
    box.manifest.write_text(box.manifest.read_text().replace(
        'owns = ["app"]\n', 'owns = ["app"]\njin_checks = { zone = ["app-zone"] }\n',
    ).replace('root_files = ["README.md"]', 'root_files = ["README.md", "jin.toml"]'))
    (box.repo / "jin.toml").write_text(
        '[[check]]\nid = "app-zone"\nkind = "command"\nlevel = "zone"\n'
        'run = ["true"]\ncovers = ["shared/check.py"]\n'
    )
    box.git("add", "jin.toml")
    box.git("commit", "-qm", "add check")
    box.git("branch", "-f", "integration", "HEAD")
    box.git("branch", "-f", "landing", "HEAD")
    fake_dir = box.root / "fake-bin"
    fake_dir.mkdir()
    fake = fake_dir / "ccjin"
    fake.write_text('#!/usr/bin/env python3\nimport json\n'
                    'print(json.dumps({"checks": [{"id": "app-zone", "level": "zone", '
                    '"covers": ["shared/check.py"]}], "problems": []}))\n')
    fake.chmod(0o755)
    box.env["PATH"] = f'{fake_dir}{os.pathsep}{box.env["PATH"]}'

    box.land("wo-cut", "lib", "lib-change")
    lib_tree = box.team / "wo/lib/lib-change"
    box.jj("sparse", "set", "--add", "shared", cwd=lib_tree)
    (lib_tree / "shared").mkdir()
    (lib_tree / "shared/check.py").write_text("partner check input\n")
    box.jj("commit", "-m", "partner check input", cwd=lib_tree)
    box.land("join", "lib-change")
    tree = box.cut("wa")
    assert not (tree / "shared/check.py").exists()

    box.land("set", "S", "lib:wl", "app:wa")
    assert "shared/check.py" in box.record("wa")["paths"]
    (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    box.land("join", "wa", expected=3)
    assert (tree / "shared/check.py").is_file()


@pytest.mark.parametrize("folder", ["dropped", "folder-gone", "not-a-workspace"])
def test_restamp_drops_departed_partner(sandbox, folder):
    box = sandbox
    box.manifest.write_text(box.manifest.read_text().replace(
        '[land]\n', '[[lanes]]\nname = "other"\npath = "other"\n[land]\n',
    ))
    box.cut("bootstrap")
    box.land("folder-remove", "bootstrap")
    box.land("wo-cut", "lib", "lib-bootstrap")
    box.land("folder-remove", "lib-bootstrap")
    app, lib = (box.commit_id(f"zone/{zone}") for zone in ("app", "lib"))
    if folder == "dropped":
        box.land("set", "S", "lib:wl", "app:wa")
        tree = box.cut("wa")
    box.land("wo-cut", "other", "other-change")
    other_tree = box.team / "wo/other/other-change"
    (other_tree / "other/hidden.txt").write_text("other zone change\n")
    box.jj("commit", "-m", "other zone change", cwd=other_tree)
    box.land("join", "other-change")
    other = box.commit_id("zone/other")
    assert other not in (app, lib)
    box.land("set", "S", "lib:wl", "app:wa", "other:wo")
    if folder != "dropped":
        tree = box.cut("wa")
    assert box.record("wa")["merge_parents"] == [app, lib, other]
    assert box.jj("log", "--no-graph", "-r", f"{other} & ::@", "-T", "commit_id", cwd=tree).stdout == (
        other if folder != "dropped" else ""
    )
    if folder != "dropped":
        shutil.rmtree(tree)
    if folder == "not-a-workspace":
        (tree / ".pytest_cache").mkdir(parents=True)
        (tree / ".pytest_cache" / "state").write_text("cache\n")
    box.land("set", "S", "lib:wl", "app:wa")
    assert box.record("wa")["merge_parents"] == [app, lib]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
