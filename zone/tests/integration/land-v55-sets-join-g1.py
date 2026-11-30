"""Set-member joins across partner merges and zone squashes."""
import importlib

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
repository_seed = sets_setup.repository_seed
sandbox = sets_setup.sandbox
g4_sandbox = sets_setup.g4_sandbox
pytestmark = sets_setup.pytestmark
set_with_lib_change = sets_setup.set_with_lib_change
shared_partner_commit = sets_setup.shared_partner_commit


@pytest.mark.parametrize("g1_fails", [True, False], ids=["g1-fails", "g1-passes"])
def test_join_waits_for_g1_on_partner_merge(set_with_lib_change, g1_fails):
    box, app, lib = set_with_lib_change
    tree = box.cut("wa")
    (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    first = box.land("join", "wa", expected=3)
    assert first.returncode == 3
    assert box.commit_id("zone/app") == app

    if g1_fails:
        (tree / "app/a.txt").write_text("application fix\n")
        box.jj("commit", "-m", "application fix", cwd=tree)
        retry = box.land("join", "wa", expected=3)
        assert retry.returncode == 3
        assert box.commit_id("zone/app") == app
        fix = box.commit_id('description(substring:"application fix") & ::@', cwd=tree)
        fix_parents = box.jj("log", "--no-graph", "-r", f"parents({fix})",
                             "-T", 'commit_id ++ "\\n"', cwd=tree).stdout.splitlines()
        assert len(fix_parents) == 1
        assert fix_parents[0] != lib
        parents = box.jj("log", "--no-graph", "-r", "parents(@)",
                         "-T", 'commit_id ++ "\\n"', cwd=tree).stdout.splitlines()
        assert len(parents) == 2
        assert set(parents) == {fix, lib}
        return

    joined = box.land("join", "wa")
    assert joined.returncode == 0
    assert joined.stdout == "joined wa: zone/app\n"
    new_app = box.commit_id("zone/app")
    assert new_app != app
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "application change\n"
    assert box.jj("diff", "-r", "zone/app", "--name-only").stdout == "app/a.txt\n"
    assert box.jj("file", "show", "-r", "zone/app", "lib/l.txt").stdout == "dependency\n"
    assert box.jj("log", "--no-graph", "-r", f"{lib} & ::zone/app", "-T", "commit_id").stdout == ""
    assert box.commit_id("zone/lib") == lib
    assert not tree.exists()
    assert not (box.land_dir / "wo" / "wa.json").exists()
    record = box.record("wa", "retired.json")
    assert record["joined"]
    assert record["removed_by"] == "join"
    assert record["merge_parents"] == [new_app, lib]


def test_join_after_two_committed_empty_partner_merges(set_with_lib_change):
    box, app, lib = set_with_lib_change
    tree = box.cut("wa")
    (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    first = box.land("join", "wa", expected=3)
    assert first.returncode == 3
    assert box.commit_id("zone/app") == app

    box.jj("commit", "-m", "merge", cwd=tree)
    first_merge = box.commit_id("@-", cwd=tree)
    box.jj("new", "@-", "zone/lib", cwd=tree)
    box.jj("commit", "-m", "merge again", cwd=tree)
    second_merge = box.commit_id("@-", cwd=tree)
    assert first_merge != second_merge
    for merge in (first_merge, second_merge):
        assert box.jj("diff", "-r", merge, "--name-only", cwd=tree).stdout == ""
        parents = box.jj("log", "--no-graph", "-r", f"parents({merge})",
                         "-T", 'commit_id ++ "\\n"', cwd=tree).stdout.splitlines()
        assert len(parents) == 2
        assert lib in parents

    joined = box.land("join", "wa")
    assert joined.returncode == 0
    assert joined.stdout == "joined wa: zone/app\n"
    commits = box.jj("log", "--no-graph", "-r", f"{app}..zone/app", "-T",
                     'commit_id ++ "\\n"').stdout.splitlines()
    assert len(commits) == 1
    assert box.jj("diff", "-r", commits[0], "--name-only").stdout == "app/a.txt\n"
    assert box.jj("log", "--no-graph", "-r", f"{lib} & ::zone/app", "-T", "commit_id").stdout == ""


def test_join_judges_each_partner_delta(sandbox):
    box = sandbox
    box.manifest.write_text(box.manifest.read_text().replace(
        '[land]\n', '[[lanes]]\nname = "other"\npath = "other"\n[land]\n',
    ))
    initial = box.cut("initial")
    (initial / "app/a.txt").write_text("initial app change\n")
    box.jj("commit", "-m", "initial app change", cwd=initial)
    box.land("join", "initial")
    box.land("wo-cut", "lib", "lib-change")
    lib_tree = box.team / "wo/lib/lib-change"
    (lib_tree / "lib/l.txt").write_text("updated library\n")
    box.jj("commit", "-m", "library change", cwd=lib_tree)
    box.land("join", "lib-change")
    box.land("set", "S", "lib:wl", "app:wa", "other:wo")
    tree = box.cut("wa")
    app = box.commit_id("zone/app")
    lib = box.commit_id("zone/lib")
    other = box.commit_id("zone/other")
    assert other == box.seed
    assert box.jj("log", "--no-graph", "-r", "zone/other & ::zone/app", "-T", "commit_id").stdout == other
    assert box.jj("log", "--no-graph", "-r", "zone/lib & ::zone/app", "-T", "commit_id").stdout == ""
    (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    first = box.land("join", "wa", expected=3)
    assert first.returncode == 3
    assert first.stdout.startswith("moved wa:")
    assert box.commit_id("zone/app") == app

    (tree / "app/a.txt").write_text("later staged change\n")
    box.git("add", "app/a.txt", cwd=tree)
    refused = box.land("join", "wa", expected=5)
    assert "uncommitted changes" in refused.stderr
    assert box.commit_id("zone/app") == app
    (tree / "app/a.txt").write_text("application change\n")
    box.git("add", "app/a.txt", cwd=tree)

    joined = box.land("join", "wa")
    assert joined.returncode == 0
    assert joined.stdout == "joined wa: zone/app\n"
    assert box.commit_id("zone/app") != app
    assert box.commit_id("zone/lib") == lib
    assert box.commit_id("zone/other") == other
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "application change\n"


@pytest.mark.parametrize("action, edit, partners", [
    ("join", "none", 1),
    ("join", "unstaged", 1),
    ("join", "staged", 1),
    ("folder-remove", "unstaged", 1),
    ("join", "own-staged-snapshotted", 1),
    ("join", "both-staged-snapshotted", 1),
    ("folder-remove", "both-staged-snapshotted", 1),
    ("join", "unicode-staged-snapshotted", 1),
    ("join", "none", 2),
    ("join", "staged", 2),
], ids=["clean-join", "join-unstaged-edit", "join-staged-edit", "remove-unstaged-edit",
        "join-own-staged-snapshotted", "join-both-staged-snapshotted", "remove-both-staged-snapshotted",
        "join-unicode-staged-snapshotted", "two-partners-clean-join", "two-partners-staged-edit"])
def test_join_with_both_sides_changed_shared_path(sandbox, action, edit, partners):
    box = sandbox
    if partners == 2:
        box.manifest.write_text(box.manifest.read_text().replace(
            '[land]\n', '[[lanes]]\nname = "other"\npath = "other"\n[land]\n',
        ).replace('root_files = ["README.md"]', 'root_files = ["README.md", "other.txt"]'))
    shared = "line\u2028sep.txt" if edit == "unicode-staged-snapshotted" else "README.md"
    if shared != "README.md":
        box.manifest.write_text(box.manifest.read_text().replace(
            'root_files = ["README.md"]', f'root_files = ["README.md", "{shared}"]',
        ))
    initial = box.cut("initial")
    (initial / shared).write_text("first\n2\n3\n4\n5\nlast\n")
    box.jj("commit", "-m", "shared base", cwd=initial)
    box.land("join", "initial")
    box.jj("bookmark", "set", "zone/lib", "-r", "zone/app")
    box.land("wo-cut", "lib", "lib-change")
    lib_tree = box.team / "wo/lib/lib-change"
    (lib_tree / shared).write_text("partner\n2\n3\n4\n5\nlast\n")
    box.jj("commit", "-m", "partner change", cwd=lib_tree)
    box.land("join", "lib-change")
    if partners == 2:
        box.jj("bookmark", "set", "zone/other", "-r", "zone/app")
        box.land("wo-cut", "other", "other-change")
        other_tree = box.team / "wo/other/other-change"
        (other_tree / shared).write_text("first\n2\n3\nother\n5\nlast\n")
        (other_tree / "other.txt").write_text("second partner only\n")
        box.jj("commit", "-m", "second partner change", cwd=other_tree)
        box.land("join", "other-change")
    box.land("set", "S", "lib:wl", "app:wa", *(["other:wo"] if partners == 2 else []))
    tree = box.cut("wa")
    app = box.commit_id("zone/app")
    (tree / shared).write_text("first\n2\n3\n4\n5\nmember\n")
    (tree / "app/a.txt").write_text("member only\n")
    box.jj("commit", "-m", "member change", cwd=tree)
    moved = box.land("join", "wa", expected=3)
    assert moved.returncode == 3
    assert moved.stdout.startswith("moved wa:")
    assert box.commit_id("zone/app") == app
    assert box.jj("diff", "-r", "@", "--name-only", cwd=tree).stdout == ""
    assert len(box.jj("log", "--no-graph", "-r", "parents(@)", "-T", 'commit_id ++ "\\n"',
                      cwd=tree).stdout.splitlines()) == 1 + partners
    merged = "partner\n2\n3\nother\n5\nmember\n" if partners == 2 else "partner\n2\n3\n4\n5\nmember\n"
    assert (tree / shared).read_text() == merged

    if edit != "none":
        if edit == "own-staged-snapshotted":
            (tree / "app/a.txt").write_text("own staged edit\n")
            box.git("add", "app/a.txt", cwd=tree)
            box.jj("status", cwd=tree)
        else:
            (tree / shared).write_text("hand edit\n")
            if edit in ("staged", "both-staged-snapshotted", "unicode-staged-snapshotted"):
                box.git("add", shared, cwd=tree)
            if edit in ("both-staged-snapshotted", "unicode-staged-snapshotted"):
                box.jj("status", cwd=tree)
        refused = box.land(action, "wa", expected=5)
        assert refused.returncode == 5
        assert "uncommitted changes" in refused.stderr
        assert box.commit_id("zone/app") == app
        assert tree.exists()
        return

    joined = box.land("join", "wa")
    assert joined.returncode == 0
    assert joined.stdout == "joined wa: zone/app\n"
    assert box.jj("file", "show", "-r", "zone/app", "README.md").stdout == "first\n2\n3\n4\n5\nmember\n"
    assert box.jj("file", "show", "-r", "zone/lib", "README.md").stdout == "partner\n2\n3\n4\n5\nlast\n"
    if partners == 2:
        assert box.jj("file", "show", "-r", "zone/other", "README.md").stdout == "first\n2\n3\nother\n5\nlast\n"


@pytest.mark.parametrize("cut_before_set", [False, True], ids=["member-cut-in-set", "restamped-plain-folder"])
def test_join_with_duplicate_partner_commits(shared_partner_commit, cut_before_set):
    box, app, lib = shared_partner_commit
    if cut_before_set:
        tree = box.cut("wa")
    box.land("set", "S", "lib:wl", "app:wa", "other:wo")
    if not cut_before_set:
        tree = box.cut("wa")
    (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    moved = box.land("join", "wa", expected=3)
    assert moved.returncode == 3
    assert moved.stdout.startswith("moved wa:")
    assert box.commit_id("zone/app") == app

    joined = box.land("join", "wa")
    assert joined.returncode == 0
    assert joined.stdout == "joined wa: zone/app\n"
    assert box.commit_id("zone/app") != app
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "application change\n"
    assert box.jj("log", "--no-graph", "-r", f"{lib} & ::zone/app", "-T", "commit_id").stdout == ""


def test_set_member_joins_after_two_squashes(g4_sandbox):
    box = g4_sandbox
    tree = box.cut("late-member")
    assert box.record("late-member")["v55_set"] == "S"
    parents = box.jj("log", "--no-graph", "-r", "@", "-T",
                     'parents.map(|c| c.commit_id()).join(" ")', cwd=tree).stdout.split()
    assert parents == [box.commit_id("zone/app"), box.commit_id("zone/lib")]

    box.land("zit", "app")
    _, app_change, app_squash = box.land("squash", "app", "-m", "first app squash").stdout.split()
    box.land("zit", "lib")
    _, lib_change, lib_squash = box.land("squash", "lib", "-m", "lib squash").stdout.split()
    box.land("approve", app_change, app_squash)
    box.land("approve", lib_change, lib_squash)
    box.land("land-change", "--all")
    box.land("land-verdict", "pass")
    assert box.record("late-member")["v55_set"] == "S"

    later = box.cut("later")
    (later / "app/b.txt").write_text("second squash work\n")
    box.jj("commit", "-m", "second squash work", cwd=later)
    box.land("join", "later")
    box.land("zit", "app")
    box.land("squash", "app", "-m", "second app squash")
    squash = box.commit_id("zone/app")

    (tree / "app/member.txt").write_text("member work\n")
    box.jj("commit", "-m", "member work", cwd=tree)
    moved = box.land("join", "late-member", expected=3)
    assert moved.stdout.startswith("moved late-member:")
    joined = box.land("join", "late-member")
    assert joined.stdout == "joined late-member: zone/app\n"

    member_commits = box.jj("log", "--no-graph", "-r", f"{squash}..zone/app", "-T",
                            'commit_id ++ "\\n"').stdout.splitlines()
    assert len(member_commits) == 1
    assert box.jj("diff", "-r", member_commits[0], "--name-only").stdout == "app/member.txt\n"
    for path, content in [("app/member.txt", "member work\n"), ("app/a.txt", "app change\n"),
                          ("app/b.txt", "second squash work\n")]:
        assert box.jj("file", "show", "-r", "zone/app", path).stdout == content
    for revset in ("divergent()", "::zone/app & conflicts()"):
        assert box.jj("log", "--no-graph", "-r", revset, "-T", "commit_id").stdout == ""


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
