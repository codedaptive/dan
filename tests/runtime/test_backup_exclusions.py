# codechi:test zit
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeBackupMarker, FakeFiles
from dan.fakes.proc import FakeProc
from dan.model.process import Result
from dan.ports.session import Backup, BackupPorts
from dan.runtime.exclusions import BATCH, exclude


def test_refused_paths_are_batched_in_order():
    clock = FakeClock()
    proc = FakeProc(clock)
    calls = []

    def tmutil(request):
        calls.append(list(request.argv))
        return 0, Result(0)

    proc.programs["tmutil"] = tmutil
    paths = [f"/output/{i}" for i in range(BATCH + 2)]
    marker = FakeBackupMarker(refused=paths[1:])
    ports = BackupPorts(proc=proc, files=FakeFiles(clock=clock), backup=Backup(lambda: "Darwin", marker))
    assert exclude(ports, paths) == len(paths)
    assert marker.excluded == {paths[0]}
    assert calls == [["tmutil", "addexclusion", *paths[1:-1]], ["tmutil", "addexclusion", paths[-1]]]


def test_fallback_start_failure_counts_only_marked_paths():
    clock = FakeClock()
    marker = FakeBackupMarker(refused=["/refused"])
    ports = BackupPorts(proc=FakeProc(clock), files=FakeFiles(clock=clock), backup=Backup(lambda: "Darwin", marker))
    assert exclude(ports, ["/marked", "/refused"]) == 1
    assert marker.excluded == {"/marked"}


def test_team_includes_only_land_trees_and_existing_build_output(runtime_session, tmp_path, shared_files):
    from dan.runtime.exclusions import team_paths

    root, outside = tmp_path / "team", tmp_path / "team-other"
    tree, land = root / "wo/cli/item", root / "land/itest"
    for folder in (land / ".build", tree / "DerivedData", tree / "web/node_modules", tree / "kit/.build",
                   tree / "untracked/target", outside / "target"):
        shared_files.ensure_folder(folder)
    listing = "".join(f"worktree {p}\n\n" for p in (tree, land, outside, root / "missing"))

    def git(request):
        if request.argv[3] == "worktree":
            return 0, Result(0, listing.encode())
        assert request.argv[2:4] == (str(tree), "ls-files")
        return 0, Result(0, b"web/package.json\0kit/Package.swift\0absent/Cargo.toml\0")

    runtime_session.ports.proc.programs["git"] = git
    assert set(team_paths(runtime_session.ports, root, root / "repo")) == {
        land, tree / "DerivedData", tree / "web/node_modules", tree / "kit/.build"}
    assert not shared_files.exists(tree / "absent/target")
    assert not shared_files.exists(root / "land/validate")
