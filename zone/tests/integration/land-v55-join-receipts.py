"""Join includes post-commit tn receipts only for teams that run tn."""
import importlib

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
repository_seed = sets_setup.repository_seed
sandbox = sets_setup.sandbox
pytestmark = sets_setup.pytestmark


@pytest.mark.parametrize(
    "root_files, expected",
    [
        ('["README.md", "tensile.toml", "validation"]', 0),
        ('["README.md", "validation"]', 5),
    ],
    ids=["tn", "no tn"],
)
def test_join_post_commit_tn_receipts(sandbox, root_files, expected):
    box = sandbox
    box.manifest.write_text(box.manifest.read_text().replace(
        'root_files = ["README.md"]', f'root_files = {root_files}',
    ))
    tree = box.cut("receipt")
    original = box.commit_id("zone/app")
    (tree / "app/a.txt").write_text("application change\n")
    receipt = tree / "validation/tensile/run.json"
    receipt.parent.mkdir(parents=True, exist_ok=True)
    (receipt.parent / "previous.json").write_text('{"result":"previous"}\n')
    box.jj("commit", "-m", "application change", cwd=tree)
    receipt.write_text('{"result":"pass"}\n')
    if expected == 5:
        result = box.land("join", "receipt", expected=5)
        assert result.returncode == 5
        assert "uncommitted changes" in result.stderr
        assert "validation/tensile/run.json" in result.stderr
        assert box.commit_id("zone/app") == original
        return
    (tree / "app/b.txt").write_text("uncommitted work\n")

    held = box.land("join", "receipt", expected=5)
    assert held.returncode == 5
    assert "app/b.txt" in held.stderr
    assert "validation/tensile/run.json" not in held.stderr
    assert box.commit_id("zone/app") == original
    box.jj("commit", "-m", "second change", cwd=tree)
    result = box.land("join", "receipt", expected=0)
    assert result.returncode == 0
    assert result.stdout == "joined receipt: zone/app\n"
    assert box.jj("file", "show", "-r", "zone/app", "validation/tensile/run.json").stdout == '{"result":"pass"}\n'
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "application change\n"
    assert box.jj("file", "show", "-r", "zone/app", "app/b.txt").stdout == "uncommitted work\n"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
