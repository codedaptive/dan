"""Record retirement/readers and save_wo joined across real OS processes.

The first case retires a joined request at join, then drives ZIT's remove_joined
boundary and folder-remove's real CLI across Git/jj workspaces and shared land/wo.
Pipes place another request's retirement after enumeration but before the reader
opens its record. The second case overlaps two actual save_wo calls at publication.
Neither uses sleeps or asserts elapsed time. The real-jj sandbox checks user config unchanged.
"""

from contextlib import contextmanager
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

from test_land_v55_real import (
    TeamSandbox, cl, pytestmark, repository_seed, sandbox,
)


def _checkpoint(message: str, release: str) -> None:
    print(message, flush=True)
    received = sys.stdin.readline()
    assert received == f"{release}\n", f"expected {release!r}, received {received!r}"


def _folders(manifest: Path) -> None:
    team = cl.Team(manifest)
    raced = team.wo_file("aaa-retiring")
    read_text = Path.read_text

    def read_after_retirement(path, *args, **kwargs):
        if path == raced:
            # remove_joined has already materialized its sorted glob here.
            _checkpoint("folders-enumerated", "retired")
        return read_text(path, *args, **kwargs)

    with patch.object(Path, "read_text", read_after_retirement):
        cl.remove_joined(team, "app", cl.jj_config(team))
    print("folders-finished", flush=True)


def _retire(manifest: Path) -> None:
    target = manifest.parent / "team/land/wo/aaa-retiring.retired.json"
    replace = Path.replace

    def publish_after_inspection(path, destination):
        if Path(destination) == target:
            # The actual writer has staged bytes but has not published them.
            _checkpoint("retire-staged", "publish")
        return replace(path, destination)

    with patch.object(Path, "replace", publish_after_inspection):
        cl.main([str(manifest), "folder-remove", "aaa-retiring"])


def _payload(writer: str) -> dict:
    return {"wo": "shared", "zone": "app", "writer": writer, "payload": writer * 8192}


def _save(manifest: Path, writer: str) -> None:
    team = cl.Team(manifest)
    target = team.wo_file("shared")
    replace = Path.replace

    def publish_after_other_writer(path, destination):
        if Path(destination) == target:
            _checkpoint(f"save-staged-{writer}", "publish")
        return replace(path, destination)

    with patch.object(Path, "replace", publish_after_other_writer):
        team.save_wo(_payload(writer))


@contextmanager
def _process(box: TeamSandbox, mode: str, *args: str):
    with subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), mode, str(box.manifest), *args],
        cwd=box.repo, env=box.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, text=True,
    ) as process:
        try:
            yield process
        finally:
            # On an assertion, release resources without leaving a paused child.
            if process.poll() is None:
                process.kill()


def _expect(process: subprocess.Popen, message: str) -> None:
    line = process.stdout.readline()
    assert line == f"{message}\n", f"expected {message!r}, got {line!r}"


def _json_records(box: TeamSandbox) -> dict[str, dict]:
    records = {}
    for path in (box.land_dir / "wo").glob("*.json"):
        assert ".tmp" not in path.name, f"temporary file exposed to record readers: {path.name}"
        records[path.name] = json.loads(path.read_text())
    return records


def test_remove_joined_and_folder_remove_join_real_processes_and_jj(sandbox: TeamSandbox) -> None:
    box = sandbox
    box.land("wo-cut", "lib", "aaa-retiring")
    unjoined = box.cut("yyy-unjoined")
    joined = box.cut("zzz-joined")
    (joined / "app/a.txt").write_text("joined application edit\n")
    box.jj("commit", "-m", "joined application edit", cwd=joined)
    box.land("join", "zzz-joined")
    assert not joined.exists()
    assert box.record("zzz-joined", "retired.json")["joined"]
    assert box.record("zzz-joined", "retired.json")["removed_by"] == "join"
    retired_tree = box.team / "wo/lib/aaa-retiring"

    with _process(box, "folders") as folders:
        _expect(folders, "folders-enumerated")
        with _process(box, "retire") as retire:
            _expect(retire, "retire-staged")
            records = _json_records(box)
            assert set(records) == {"aaa-retiring.json", "yyy-unjoined.json", "zzz-joined.retired.json"}
            # A real pending write exists, but glob("*.json") cannot expose it.
            assert any(path.name.endswith(".tmp") for path in (box.land_dir / "wo").iterdir())
            stdout, stderr = retire.communicate("publish\n")
            assert retire.returncode == 0, f"retirement exited {retire.returncode}: {stdout}{stderr}"
        assert not (box.land_dir / "wo/aaa-retiring.json").exists()
        stdout, stderr = folders.communicate("retired\n")
        assert folders.returncode == 0, f"folders exited {folders.returncode}: {stdout}{stderr}"
        assert "folders-finished" in stdout.splitlines()

    records = _json_records(box)
    assert set(records) == {
        "aaa-retiring.retired.json", "yyy-unjoined.json", "zzz-joined.retired.json",
    }
    assert records["aaa-retiring.retired.json"]["removed_by"] == "folder-remove"
    assert records["zzz-joined.retired.json"]["removed_by"] == "join"
    assert records["yyy-unjoined.json"]["wo"] == "yyy-unjoined"
    assert not retired_tree.exists()
    assert not joined.exists()
    assert unjoined.is_dir()
    assert not any(path.name.endswith(".tmp") for path in (box.land_dir / "wo").iterdir())


def test_save_wo_joins_two_real_writers_to_one_parseable_record(sandbox: TeamSandbox) -> None:
    box = sandbox
    with patch.dict(cl.os.environ, box.env, clear=True):
        cl.Team(box.manifest).save_wo({"wo": "shared", "zone": "app", "writer": "initial"})

    with _process(box, "save", "A") as first:
        _expect(first, "save-staged-A")
        with _process(box, "save", "B") as second:
            _expect(second, "save-staged-B")
            assert _json_records(box) == {
                "shared.json": {"wo": "shared", "zone": "app", "writer": "initial"},
            }
            first_stdout, first_stderr = first.communicate("publish\n")
            second_stdout, second_stderr = second.communicate("publish\n")

    # Check the final record separately from the writer exit codes: valid JSON with
    # B's full payload and two successful save calls are both required.
    assert _json_records(box) == {"shared.json": _payload("B")}
    assert [first.returncode, second.returncode] == [0, 0], (
        f"concurrent save_wo exit codes: A={first.returncode}, B={second.returncode}\n"
        f"A: {first_stdout}{first_stderr}\nB: {second_stdout}{second_stderr}"
    )
    assert not any(path.name.endswith(".tmp") for path in (box.land_dir / "wo").iterdir())


if __name__ == "__main__":
    mode, manifest, *arguments = sys.argv[1:]
    if mode == "folders":
        _folders(Path(manifest))
    elif mode == "retire":
        _retire(Path(manifest))
    elif mode == "save":
        _save(Path(manifest), *arguments)
    else:
        raise ValueError(f"unknown worker mode: {mode}")
