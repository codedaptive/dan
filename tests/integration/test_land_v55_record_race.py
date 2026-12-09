"""save_wo joined across real OS processes.

Two actual save_wo calls overlap at publication: pipes hold each writer after it
has staged its bytes, before it publishes them. No sleeps, no elapsed-time asserts.
The shared sandbox checks user jj config unchanged.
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
    if mode == "save":
        _save(Path(manifest), *arguments)
    else:
        raise ValueError(f"unknown worker mode: {mode}")
