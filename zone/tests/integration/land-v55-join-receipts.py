"""Join includes post-commit ccjin receipts only for teams that run ccjin."""
import importlib

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
repository_seed = sets_setup.repository_seed
sandbox = sets_setup.sandbox
pytestmark = sets_setup.pytestmark
set_with_lib_change = sets_setup.set_with_lib_change


@pytest.mark.parametrize(
    "root_files, expected",
    [
        ('["README.md", "jin.toml", "validation"]', 0),
        ('["README.md", "validation"]', 5),
    ],
    ids=["ccjin", "no ccjin"],
)
def test_join_post_commit_ccjin_receipts(sandbox, root_files, expected):
    box = sandbox
    box.manifest.write_text(box.manifest.read_text().replace(
        'root_files = ["README.md"]', f'root_files = {root_files}',
    ))
    tree = box.cut("receipt")
    original = box.commit_id("zone/app")
    (tree / "app/a.txt").write_text("application change\n")
    receipt = tree / "validation/jin/run.json"
    receipt.parent.mkdir(parents=True, exist_ok=True)
    (receipt.parent / "previous.json").write_text('{"result":"previous"}\n')
    box.jj("commit", "-m", "application change", cwd=tree)
    receipt.write_text('{"result":"pass"}\n')
    if expected == 5:
        result = box.land("join", "receipt", expected=5)
        assert result.returncode == 5
        assert "uncommitted changes" in result.stderr
        assert "validation/jin/run.json" in result.stderr
        assert box.commit_id("zone/app") == original
        return
    (tree / "app/b.txt").write_text("uncommitted work\n")

    held = box.land("join", "receipt", expected=5)
    assert held.returncode == 5
    assert "app/b.txt" in held.stderr
    assert "validation/jin/run.json" not in held.stderr
    assert box.commit_id("zone/app") == original
    box.jj("commit", "-m", "second change", cwd=tree)
    result = box.land("join", "receipt", expected=0)
    assert result.returncode == 0
    assert result.stdout == "joined receipt: zone/app\n"
    assert box.jj("file", "show", "-r", "zone/app", "validation/jin/run.json").stdout == '{"result":"pass"}\n'
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "application change\n"
    assert box.jj("file", "show", "-r", "zone/app", "app/b.txt").stdout == "uncommitted work\n"

    # A new folder starts on the zone: receipts get a commit of their own, the rest stays in @.
    tree = box.cut("receipt")
    receipt = tree / "validation/jin/run.json"
    receipt.write_text('{"result":"rerun"}\n')
    (tree / "app/c.txt").write_text("more uncommitted work\n")
    held = box.land("join", "receipt", expected=5)
    assert held.returncode == 5
    assert "app/c.txt" in held.stderr
    assert "validation/jin/run.json" not in held.stderr
    (tree / "app/c.txt").unlink()
    result = box.land("join", "receipt", expected=0)
    assert result.returncode == 0
    assert box.jj("file", "show", "-r", "zone/app", "validation/jin/run.json").stdout == '{"result":"rerun"}\n'
    assert "app/c.txt" not in box.jj("file", "list", "-r", "zone/app").stdout.splitlines()


def test_join_set_member_carries_receipts(set_with_lib_change):
    box = set_with_lib_change[0]
    box.manifest.write_text(box.manifest.read_text().replace(
        'root_files = ["README.md"]', 'root_files = ["README.md", "jin.toml", "validation"]',
    ))
    tree = box.cut("wa")
    (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    moved = box.land("join", "wa", expected=3)
    assert moved.returncode == 3
    receipt = tree / "validation/jin/run.json"
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text('{"result":"set pass"}\n')
    joined = box.land("join", "wa", expected=0)
    assert joined.returncode == 0
    assert joined.stdout == "joined wa: zone/app\n"
    assert box.jj("file", "show", "-r", "zone/app", "validation/jin/run.json").stdout == '{"result":"set pass"}\n'


@pytest.mark.parametrize("shape", ["receipts-only", "mixed", "receipts-first"])
def test_join_set_member_committed_receipts(set_with_lib_change, shape):
    box, app, lib = set_with_lib_change
    box.manifest.write_text(box.manifest.read_text().replace(
        'root_files = ["README.md"]', 'root_files = ["README.md", "jin.toml", "validation"]',
    ))
    tree = box.cut("wa")
    if shape != "receipts-first":
        (tree / "app/a.txt").write_text("application change\n")
        box.jj("commit", "-m", "application change", cwd=tree)
        assert box.land("join", "wa", expected=3).returncode == 3
    receipt = tree / "validation/jin/run.json"
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text('{"result":"set pass"}\n')
    if shape == "mixed":
        (tree / "app/a.txt").write_text("application fix\n")
    box.jj("commit", "-m", "receipts", cwd=tree)
    if shape == "receipts-first":
        parents = box.jj("log", "--no-graph", "-r", "parents(@-)", "-T", 'commit_id ++ "\\n"', cwd=tree)
        assert set(parents.stdout.splitlines()) == {app, lib}
    joined = box.land("join", "wa", expected=3 if shape == "mixed" else 0)
    if shape == "mixed":
        assert joined.returncode == 3
        assert joined.stdout.startswith("moved wa:")
        assert box.commit_id("zone/app") == app
        return
    assert joined.returncode == 0
    assert joined.stdout == "joined wa: zone/app\n"
    assert box.jj("file", "show", "-r", "zone/app", "validation/jin/run.json").stdout == '{"result":"set pass"}\n'
    if shape != "receipts-first":
        assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "application change\n"
    assert box.jj("log", "--no-graph", "-r", f"{lib} & ::zone/app", "-T", "commit_id").stdout == ""


@pytest.mark.parametrize("ccjin", [True, False], ids=["ccjin", "non-ccjin"])
def test_join_test_records(sandbox, ccjin):
    box = sandbox
    if ccjin:
        box.manifest.write_text(box.manifest.read_text().replace(
            'root_files = ["README.md"]', 'root_files = ["README.md", "jin.toml", "validation"]'))
    tree = box.cut("records")
    box.jj("sparse", "set", "--add", ".test-record-old.json", cwd=tree)
    (tree / "app/a.txt").write_text("request change\n")
    (tree / ".test-record-old.json").write_text('old receipt\n')
    box.jj("--config", 'snapshot.auto-track="all()"', "commit", "-m", "request", cwd=tree)
    assert ".test-record-old.json" in box.jj("file", "list", "-r", "@-", cwd=tree).stdout.splitlines()
    result = box.land("join", "records")
    assert result.returncode == 0
    paths = box.jj("file", "list", "-r", "zone/app").stdout.splitlines()
    if ccjin:
        assert ".test-record-old.json" in paths
        assert box.jj("file", "show", "-r", "zone/app", ".test-record-old.json").stdout == "old receipt\n"
    else:
        assert ".test-record-old.json" not in paths


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
