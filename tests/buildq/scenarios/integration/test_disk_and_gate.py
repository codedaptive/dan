# codechi:test zit
"""Only idle, unheld outputs may be moved to trash."""
import json

import pytest
from dan.buildq.runner.constants import CLASS_NICE, CLASSES
from dan.buildq.runner.load_config import load_config
from dan.buildq.watchdog.sweep_disk import sweep_disk
from dan.model.process import Result
from dan.testing.buildq import locked, process_listing


def test_disk_and_gate(ports, tmp_path):
    files, proc = ports.files, ports.proc
    root, q = tmp_path / "team-x", tmp_path / "queue"
    manifest = ports.root / "teams/x.toml"
    for folder in (manifest.parent, q, root / "land/wo"):
        files.ensure_folder(folder)
    files.write_atomic(manifest, f'worktree_root = "{root}"\n[land]\n')
    trees = {}
    for name in ("idle", "edited", "warm", "stray", "busy", "recent"):
        if name == "recent":
            ports.clock.sleep(7200)
        tree = trees[name] = root / "wo/z" / name
        files.ensure_folder(tree / "target/debug")
        files.write_atomic(tree / "target/debug/big", "x"*1000)
        ports.git.init(str(tree))
        ports.git.commit(str(tree), "initial", allow_empty=True)
        files.ensure_folder(tree / ".git")
        files.write_atomic(tree / ".git/index", "")
        if name != "stray":
            files.write_atomic(root / f"land/wo/{name}.json", json.dumps({"wo": name, "tree": str(tree)}))
    files.write_atomic(trees["edited"] / "notes.txt", "a lead's edit")
    files.write_atomic(q / "busy.json", json.dumps(dict(state="running", worktree=str(trees["busy"]))))

    ports.git.working(str(trees["edited"])).files["notes.txt"] = b"a lead's edit"

    def empty_trash(call):
        assert call.new_session and call.argv == ("sh", "-c", f"rm -rf {root / '.trash'}/*")
        for folder in files.glob(root / ".trash", "*"):
            files.remove_tree(folder)
        return 0, Result(0)

    proc.programs["sh"] = empty_trash
    with locked(files, trees["warm"] / ".git/codeteam-warm.lock"):
        assert sweep_disk(ports, q=q, free=lambda: 500) == []
        assert files.info(trees["idle"] / "target").is_dir
        sweep_disk(ports, q=q, free=lambda: 20)
        for name, tree in trees.items():
            assert files.exists(tree / "target") == (name not in ("idle", "stray")), name
            assert files.exists(tree / ".git")
        assert files.list_folder(root / ".trash") == []


@pytest.mark.parametrize("placed", [False, True])
def test_stage_five_protects_clone(ports, tmp_path, placed):
    process_listing(ports.proc)
    root, q = tmp_path / "team-x", tmp_path / "queue"
    manifest = ports.root / "teams/x.toml"
    target = root / "land/itest/target"
    stages = tmp_path / "restart/stages"
    for folder in (manifest.parent, q, target, stages):
        ports.files.ensure_folder(folder)
    ports.files.write_atomic(manifest, f'worktree_root = "{root}"\n[land]\n')
    if placed:
        copy = root / "team/manifest/x.toml"
        ports.files.ensure_folder(copy.parent)
        ports.files.copy_metadata_and_bytes(manifest, copy)
    ports.clock.sleep(7200)
    ports.proc.programs["land"] = lambda call: (60, Result(0))
    pid = ports.proc.spawn_detached(["land", str(manifest)])
    ports.files.write_atomic(stages / "1.json", json.dumps({"stage": "Stage 5", "pid": pid}))
    assert sweep_disk(ports, q=q, free=lambda: 20, devlop=tmp_path if placed else None) == []
    assert ports.files.info(target).is_dir
    assert not ports.files.glob(root / ".trash", "*-itest-target")


def test_gate_priority(ports, tmp_path):
    path = tmp_path / "queue.toml"
    ports.files.write_atomic(path, "budget = 34\n")
    assert load_config(ports, path).land_jobs == 6
    ports.files.append(path, "land_jobs = 9\n")
    assert load_config(ports, path).land_jobs == 9
    assert CLASS_NICE["land"] == 0 and CLASS_NICE["dev"] == 10
    assert set(CLASSES) <= CLASS_NICE.keys()
