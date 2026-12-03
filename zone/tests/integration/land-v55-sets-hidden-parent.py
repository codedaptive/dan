"""Set commands must not revive a parent hidden by a jj rewrite."""
import contextlib
import importlib
import io
import os
from unittest.mock import patch

sets_setup = importlib.import_module("land-v55-sets-setup")
repository_seed = sets_setup.repository_seed  # Fixture required by set_with_lib_change.
set_with_lib_change = sets_setup.set_with_lib_change
pytestmark = sets_setup.pytestmark
cl = sets_setup.helpers.cl


def _land(box, *args):
    stdout, stderr = io.StringIO(), io.StringIO()
    code = 0
    with patch.dict(os.environ, box.env, clear=True), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        try:
            cl.main([str(box.manifest), *args])
        except SystemExit as error:
            code = error.code or 0
    return code, stdout.getvalue(), stderr.getvalue()


def test_join_refuses_partner_hidden_after_read(set_with_lib_change, monkeypatch):
    box, app, _ = set_with_lib_change
    box.land("wo-cut", "lib", "wl")
    partner = box.team / "wo/lib/wl"
    (partner / "lib/l.txt").write_text("partner folder change\n")
    box.jj("commit", "-m", "partner folder change", cwd=partner)
    old = box.commit_id("@-", cwd=partner)
    change = box.jj("log", "--no-graph", "-r", old, "-T", "change_id").stdout.strip()
    tree = box.cut("wa")
    (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    recorded = box.record("wa")["merge_parents"]
    original = cl.partner_folder_tip
    rewritten = {}

    def rewrite_after_read(*args):
        result = original(*args)
        if result == old and not rewritten:
            box.jj("describe", "-r", old, "-m", "rewritten partner", cwd=partner)
            rewritten["current"] = box.commit_id(f"change_id({change})")
            rewritten["parents"] = box.jj("log", "--no-graph", "-r", "parents(@)", "-T",
                                            'commit_id ++ "\\n"', cwd=tree).stdout.splitlines()
        return result

    with monkeypatch.context() as injected:
        injected.setattr(cl, "partner_folder_tip", rewrite_after_read)
        code, _, stderr = _land(box, "join", "wa")
    assert rewritten
    assert code == 1
    assert change in stderr and rewritten["current"] in stderr
    assert box.commit_id("zone/app") == app
    assert box.jj("log", "--no-graph", "-r", "parents(@)", "-T",
                  'commit_id ++ "\\n"', cwd=tree).stdout.splitlines() == rewritten["parents"]
    assert box.jj("log", "--no-graph", "-r", f"change_id({change})", "-T",
                  'commit_id ++ "\\n"').stdout.splitlines() == [rewritten["current"]]
    assert box.record("wa")["merge_parents"] == recorded
    assert box.land("join", "wa", expected=3).stdout.startswith("moved wa:")
    assert box.land("join", "wa").stdout == "joined wa: zone/app\n"


def test_join_refuses_first_hidden_after_read(set_with_lib_change, monkeypatch):
    box, _, _ = set_with_lib_change
    tree = box.cut("wa")
    (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    change = box.jj("log", "--no-graph", "-r", "@-", "-T", "change_id", cwd=tree).stdout.strip()
    box.jj("new", "zone/app", "--no-edit", "-m", "zone advance")
    box.jj("bookmark", "move", "zone/app", "--to", 'description(substring:"zone advance")')
    zone = box.commit_id("zone/app")
    recorded = box.record("wa")["merge_parents"]
    original = cl.zone_boundary
    rewritten = {}

    def rewrite_after_read(*args):
        result = original(*args)
        first = box.commit_id(f"change_id({change})", cwd=tree)
        box.jj("describe", "-r", first, "-m", "rewritten first", cwd=tree)
        rewritten["current"] = box.commit_id(f"change_id({change})", cwd=tree)
        return result

    with monkeypatch.context() as injected:
        injected.setattr(cl, "zone_boundary", rewrite_after_read)
        code, _, stderr = _land(box, "join", "wa")
    assert rewritten
    assert code == 1
    assert change in stderr and rewritten["current"] in stderr
    assert box.commit_id("zone/app") == zone
    assert box.record("wa")["merge_parents"] == recorded
    assert box.jj("log", "--no-graph", "-r", f"change_id({change})", "-T",
                  'commit_id ++ "\\n"').stdout.splitlines() == [rewritten["current"]]


def test_join_carries_receipts_to_rewritten_head(set_with_lib_change, monkeypatch):
    box, _, _ = set_with_lib_change
    box.manifest.write_text(box.manifest.read_text().replace(
        'root_files = ["README.md"]', 'root_files = ["README.md", "jin.toml", "validation"]'))
    tree = box.cut("wa")
    (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    change = box.jj("log", "--no-graph", "-r", "@-", "-T", "change_id", cwd=tree).stdout.strip()
    receipt = tree / "validation/jin/run.json"
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text('{"result":"pass"}\n')
    original = cl.current_commits
    rewritten = []

    def rewrite_after_read(tree_arg, commits, cfg, **kwargs):
        if not rewritten:
            box.jj("describe", "-r", commits[0], "-m", "rewritten receipt head", cwd=tree)
            rewritten.append(commits[0])
        return original(tree_arg, commits, cfg, **kwargs)

    with monkeypatch.context() as injected:
        injected.setattr(cl, "current_commits", rewrite_after_read)
        code, _, _ = _land(box, "join", "wa")
    assert rewritten and code == 3
    current = box.commit_id(f"change_id({change})", cwd=tree)
    assert box.jj("file", "show", "-r", current, "validation/jin/run.json", cwd=tree).stdout == '{"result":"pass"}\n'
    assert box.jj("log", "--no-graph", "-r", f"change_id({change})", "-T",
                  'commit_id ++ "\\n"', cwd=tree).stdout.splitlines() == [current]


def test_set_end_rebases_onto_current_zone_side(set_with_lib_change):
    box, seed, _ = set_with_lib_change
    box.jj("new", seed, "--no-edit", "-m", "mutable app zone")
    old = box.commit_id('description(substring:"mutable app zone")')
    box.jj("bookmark", "move", "zone/app", "--to", old)
    tree = box.cut("wa")
    (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    change = box.jj("log", "--no-graph", "-r", old, "-T", "change_id").stdout.strip()
    box.jj("describe", "-r", old, "-m", "rewritten app zone")
    current = box.commit_id("zone/app")
    box.land("set", "S", "--end")
    assert box.jj("log", "--no-graph", "-r", f"change_id({change})", "-T",
                  'commit_id ++ "\\n"').stdout.splitlines() == [current]
    assert box.jj("log", "--no-graph", "-r", 'parents(description(substring:"application change"))',
                  "-T", 'commit_id ++ "\\n"', cwd=tree).stdout.splitlines() == [current]


def test_zit_refuses_partner_hidden_after_read(set_with_lib_change, monkeypatch):
    box, _, old = set_with_lib_change
    change = box.jj("log", "--no-graph", "-r", old, "-T", "change_id").stdout.strip()
    original = cl.commit_trees
    rewritten = {}

    def rewrite_after_read(*args):
        result = original(*args)
        box.jj("describe", "-r", old, "-m", "rewritten zit partner")
        rewritten["current"] = box.commit_id("zone/lib")
        return result

    with monkeypatch.context() as injected:
        injected.setattr(cl, "commit_trees", rewrite_after_read)
        code, _, stderr = _land(box, "zit", "app")
    assert rewritten
    assert code == 1
    assert change in stderr and rewritten["current"] in stderr
    assert box.jj("log", "--no-graph", "-r", f"change_id({change})", "-T",
                  'commit_id ++ "\\n"').stdout.splitlines() == [rewritten["current"]]
