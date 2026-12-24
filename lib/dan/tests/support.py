import json
from pathlib import Path

from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.model.process import Result

REPO = Path("/repos/ccwuji")


class Gh:
    def __init__(self):
        self.runs = {}
        self.releases = {}
        self.calls = 0
        self.fail = None

    def __call__(self, call):
        self.calls += 1
        assert call.cwd == str(REPO)
        if self.fail:
            code, stderr = self.fail
            return 0, Result(code, b"", stderr.encode())
        argv = call.argv
        if argv[1:3] == ("run", "list"):
            assert argv == (
                "gh", "run", "list", "-w", argv[4], "-e", "push", "-c", argv[8],
                "--json", "conclusion,databaseId,headSha,status,url", "-L", "20",
            )
            rows = self.runs.get((call.cwd, argv[4], argv[8]), [])
            return 0, Result(0, json.dumps(rows).encode())
        assert argv[:3] == ("gh", "release", "edit")
        assert argv[4:] == ("--prerelease=false",)
        if (call.cwd, argv[3]) not in self.releases:
            return 0, Result(1, b"", b"release not found\n")
        self.releases[call.cwd, argv[3]] = False
        return 0, Result(0)


def gh_proc(gh: Gh | None) -> FakeProc:
    proc = FakeProc(FakeClock())
    if gh is not None:
        proc.programs["gh"] = gh
    return proc


def cargo_manifest_ports(workspace: Path, manifests: dict[str, str]):
    files = {workspace / folder / "Cargo.toml": text for folder, text in manifests.items()}
    directories = {workspace}
    for path in files:
        directory = path.parent
        while directory != workspace:
            directories.add(directory)
            directory = directory.parent

    def walk(root):
        root = Path(root)
        dirs = sorted(path.name for path in directories if path != root and path.parent == root)
        names = sorted(path.name for path in files if path.parent == root)
        yield root, dirs, names
        for directory in dirs:
            yield from walk(root / directory)

    return walk, files.__contains__, files.__getitem__
