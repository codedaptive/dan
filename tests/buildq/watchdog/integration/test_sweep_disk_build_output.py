# codechi:test zit
"""Idle work-order build output is swept only when it contains no tracked files."""
import json

import pytest
from dan.buildq.watchdog.sweep_disk import sweep_disk
from dan.model.process import Result


@pytest.mark.parametrize(
    ("folder", "tracked", "swept", "repo"),
    [
        pytest.param("node_modules", False, True, "readable", id="node_modules-swept"),
        pytest.param("target", True, False, "readable", id="tracked-target-kept"),
        pytest.param("target", False, False, "dangling", id="dangling-gitdir-kept"),
    ],
)
def test_sweep_disk_build_output(ports, tmp_path, folder, tracked, swept, repo):
    files = ports.files
    root, queue = tmp_path / "team-x", tmp_path / "queue"
    tree = root / "wo/z/idle"
    manifest = ports.root / "teams/x.toml"
    for path in (manifest.parent, queue, root / "land/wo", tree / folder):
        files.ensure_folder(path)
    files.write_atomic(manifest, f'worktree_root = "{root}"\n[land]\n')
    files.write_atomic(root / "land/wo/idle.json", json.dumps({"wo": "idle", "tree": str(tree)}))
    files.write_atomic(tree / folder / "keep.txt", "content")
    if repo == "dangling":
        files.write_atomic(tree / ".git", f"gitdir: {tmp_path / 'missing'}\n")
    else:
        files.ensure_folder(tree / ".git")
        files.write_atomic(tree / ".git/index", "")
        ports.git.init(str(tree))
        if tracked:
            ports.git.working(str(tree)).files[f"{folder}/keep.txt"] = b"content"
            ports.git.stage(str(tree), (f"{folder}/keep.txt",))
        ports.git.commit(str(tree), "initial", allow_empty=True)
    ports.proc.programs["sh"] = lambda call: (0, Result(0))
    ports.clock.sleep(7200)

    lines = sweep_disk(ports, q=queue, free=lambda: 20)

    assert files.exists(tree / folder) is not swept
    if swept:
        assert len(lines) == 1
        assert f"removed {tree / folder} " in lines[0]
        moved = files.glob(root / ".trash", "*-idle-node_modules")
        assert len(moved) == 1
        assert files.read_text(moved[0] / "keep.txt") == "content"
    else:
        assert files.read_text(tree / folder / "keep.txt") == "content"
        assert lines == []
