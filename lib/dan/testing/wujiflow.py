"""History fixtures. Unit cases use in-memory ports, argv contracts observe the program through FakeProc."""
from contextlib import contextmanager
from pathlib import Path

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.git import FakeGit
from dan.fakes.proc import FakeProc
from dan.fakes.wuji import FakeWuji
from dan.model.errors import ProcessError
from dan.model.process import Result
from dan.paths.wuji import GIT


def fake_workflow(workflow, root):
    clock = FakeClock(1)
    files = FakeFiles(root, root / ".git", clock=clock, home=root)
    git = FakeGit(clock, files=files)
    git.init(str(root))
    return workflow(git, git, FakeWuji(clock), files, clock, FakeProc(clock, cwd=str(root)), lambda: "",
                    lambda: (123, "codeteam-land join 'wo x'"), Path("/home/devlop/codeteam"), {})


@contextmanager
def observed_lock(events, path, blocked=()):
    events.append(("enter", path))
    try:
        yield path.name not in blocked
    finally:
        events.append(("exit", path))


def command_case(root):
    calls, answers = [], {}

    def run(argv, **kwargs):
        calls.append((list(argv), Path(kwargs["cwd"])))
        if tuple(argv[1:]) not in answers:
            raise AssertionError(f"unexpected command: {argv}")
        code, output = answers[tuple(argv[1:])]
        return Result(code, output.encode())

    return root, calls, answers, run


def _bytes(value):
    return value if isinstance(value, bytes) else value.encode()


class HistoryCommands:
    """Feed the existing command contract cases through the process port with no host I/O."""

    def __init__(self, build, root, binary, home):
        self.clock = FakeClock(1)
        self.files = FakeFiles(root, clock=self.clock, home=home)
        # FakeProc accounts for even a zero-duration process. Observe only Wuji retries on the workflow clock.
        self.proc = FakeProc(FakeClock(), cwd=str(root))
        self.flow = build(proc=self.proc, files=self.files, clock=self.clock, binary=binary)
        self.waits = []
        self.binary = binary
        self.checkout = None

    def __call__(self, run):
        def respond(call):
            if call.argv[0] == self.binary:
                self.waits.append(call.env.get("WUJI_FOLDERS_WAIT_SECS") != "0")
            handler = self.checkout if call.argv[0] == "git" and call.argv[1] == "-C" else run
            try:
                result = handler(list(call.argv), cwd=call.cwd, env=call.env, stdin=call.stdin)
            except FileNotFoundError as error:
                raise ProcessError(str(error)) from error
            return 0, Result(result.returncode, _bytes(result.stdout), _bytes(getattr(result, "stderr", "")))

        self.proc.programs.update(dict.fromkeys((GIT, self.binary, "make"), respond))
        return self.flow


def configured_history(flow, repo, *, tree=None):
    """Share one in-memory Git object store across the two history ports."""
    tree = tree or {"a/file": "base\n", "b/file": "base\n", "validation/file": "before\n"}
    flow.wuji = history_store(flow.git, repo, tree)
    flow.wuji.initialize(repo, "main", "integration", {"a": ["a"], "b": ["b"]})
    return flow


def saved_request(wuji, repo, name, path, text, *, zone="a", partners=(), subject=None):
    folder = repo / name
    wuji.request_folder(repo, zone, name, folder, (zone,), partners=partners)
    wuji.write(folder, path, text)
    wuji.save(folder, (path,), subject or name)
    return folder


def joined_request(wuji, repo, name="r1", path="a/file", text="request work\n", **options):
    folder = saved_request(wuji, repo, name, path, text, **options)
    assert wuji.join(folder)["outcome"] == "joined"
    return folder


def approved_landing(wuji, repo, commit):
    wuji.add_evidence(repo, "approval", commit)
    tip = wuji.land(repo, commit)["integration"]
    wuji.add_evidence(repo, "g7-passed", tip)
    return tip


def history_store(git, repo, tree, *, remote=True):
    """Initialize matching branches, remote and Wuji state without using a host checkout."""
    git.working(repo).files.update({path: text.encode() for path, text in tree.items()})
    git.stage(repo)
    base = git.commit(repo, "base")
    for branch in ("zone/a", "zone/b", "integration"):
        git.create_branch(repo, branch, base)
    git.checkout(repo, "main", detached=True)
    if remote:
        remote = str(repo / "origin.git")
        git.init(remote)
        git.set_config(repo, "remote.origin.url", remote)
        git.push_ref(repo, "origin", "refs/heads/main", base)
    return FakeWuji(git.clock, tree, git=git)
