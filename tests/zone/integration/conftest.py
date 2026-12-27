import errno
import os
from contextlib import contextmanager
from importlib import import_module
from pathlib import Path

import pytest
from dan.model.errors import FileError
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.testing.zone import Checkout, fake_tree


@pytest.fixture
def zone_mk_tools(root, tmp_path):
    def setup(body):
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        zone_tool = bin_dir / "zone-tool"
        zone_tool.write_text("#!/bin/sh\n" + body)
        zone_tool.chmod(0o755)
        env_tool = bin_dir / "env-tool"
        env_tool.write_text('#!/bin/sh\n[ "$1" = env-names ] || exit 2\nshift\n'
                            'sep=\nfor name do printf "%s%s=%s" "$sep" "$name" "$name"; '
                            'sep=" "; done\nprintf "\\n"\n')
        env_tool.chmod(0o755)
        env = {name: value for name, value in os.environ.items()
               if not name.startswith((env_name("CODETEAM_ZONE").removesuffix("ZONE"), "ZONE_", "MAKE"))
               and name != "MFLAGS"}
        env.update(MAKEFILES=str(root / "zone/zone.mk"), ZONE_ENV_TOOL=str(env_tool))
        return env, zone_tool, bin_dir

    return setup


@pytest.fixture
def lock_deadline(monkeypatch):
    @contextmanager
    def deadline(files, clock, path, *, log, **kwargs):
        raise FileError(errno.ETIMEDOUT, "Lock still held after 30 seconds", str(path))
        yield

    def install(module):
        monkeypatch.setattr(import_module(module), "bounded_lock", deadline)

    return install


@pytest.fixture
def check_repo(zone_ports, tmp_path):
    p = zone_ports
    p.cwd = tmp_path / "base"
    p.git.init(str(p.cwd))
    checkout = Checkout(p, {"pkg/test_a.py": "a = 1\n", "pkg/test_b.py": "b = 1\n"})
    p.git.create_branch(checkout.repo, "zone/pkg", "HEAD")
    folder = tmp_path / "wo/pkg/r1"
    p.git.add_worktree(checkout.repo, str(folder), "HEAD", detached=True)
    git_dir = Path(p.git.git_dir(str(folder)))
    fake_tree(p.files, git_dir, {"wuji-folder.json": '{"kind": "request", "zone": "pkg"}'})
    fake_tree(p.files, folder, {".git": f"gitdir: {git_dir}\n",
                               "pkg/test_a.py": "a = 2\n",
                               "pkg/test_b.py": checkout.read("pkg/test_b.py")})
    p.git.working(str(folder)).files["pkg/test_a.py"] = b"a = 2\n"
    p.git.stage(str(folder))
    p.git.commit(str(folder), "edit a")
    p.env = {"ZONE_CHECK_CMD": "check-args", "ZONE_CHECK_GROUP_BLIND": "1"}
    log, status = [], [0]

    def record(call):
        assert call.argv[:4] == ("sh", "-c", 'check-args "$@"', "zone-check")
        log.append("".join(f"<{arg}>" for arg in call.argv[4:]) or "<>")
        return 0, Result(status[0])

    p.proc.programs["sh"] = record
    p.proc.programs["cctao"] = lambda call: (0, Result(0, stdout=b"cctao 1.0.0\n"))
    return checkout, folder, log, status


@pytest.fixture
def compound_check_repo(check_repo):
    checkout, folder, _, _ = check_repo
    p = checkout.ports
    p.env["ZONE_CHECK_CMD"] = 'py-syntax-check "$@" && tool-check "$@"'
    p.files.write_atomic(folder / "pkg/test_b.py", "def broken(:\n")
    p.git.working(str(folder)).files["pkg/test_b.py"] = b"def broken(:\n"
    p.git.stage(str(folder))
    p.git.commit(str(folder), "break b")
    calls = []

    def check(call):
        calls.append(list(call.argv[4:]))
        for path in call.argv[4:call.argv.index("--wo")]:
            if path.endswith(".py"):
                try:
                    compile(p.files.read_text(folder / path), path, "exec")
                except SyntaxError:
                    return 0, Result(1)
        return 0, Result(0)

    p.proc.programs["sh"] = check
    return checkout, folder, calls


@pytest.fixture
def live_zone_pid(zone_ports):
    from dan.fakes.proc import Invocation, Process

    p = zone_ports
    call = Invocation(("zone-tool",), str(p.cwd), {}, b"", False)
    p.proc.processes[42] = Process(call, p.clock.now_ns() // 1000, 1, 1, p.clock.monotonic() + 10000)
    return p


@pytest.fixture
def request_tree(zone_ports, tmp_path):
    p = zone_ports
    root = tmp_path / "team/wo/z/request-42"
    fake_tree(p.files, tmp_path, {
        "team/wo/z/request-42/.git": "gitdir: ../../../../gitdirs/request-42\n",
        "team/land/wo/request-42.json": "invalid json",
        "m/team.toml": '[land]\nhistory = "ccwuji"\n',
    })
    p.files.ensure_folder(tmp_path / "gitdirs/request-42")
    p.env = {env_name("CODETEAM_MANIFEST"): str(tmp_path / "m/team.toml"), "HOME": str(tmp_path)}
    p.expand = lambda path: str(tmp_path / path[2:]) if path.startswith("~/") else path
    p.git.init(str(root))
    return root, tmp_path / "m/team.toml"


def _observe_land(p, root, manifest, *, check=1, result=Result(0)):
    command = [str(p.root / "bin/codeteam-land"), str(manifest), "folder-widen", root.name, "--tree", str(root)]
    calls = []
    run = p.proc.run

    def observe(argv, **kw):
        checking = argv[-1] == "--check"
        assert argv == command + (["--check"] if checking else [])
        assert kw == {"capture": "both" if checking else "stdout", "stdin": None, "env": p.env}
        assert kw["env"] is not p.env
        calls.append("check" if checking else "widen")
        return run(argv, **kw)

    def land(call):
        answer = check if call.argv[-1] == "--check" else result
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, int):
            answer = Result(answer, b"check output\n")
        return 0, answer() if callable(answer) else answer

    p.proc.run = observe
    p.proc.programs[command[0]] = land
    return calls


@pytest.fixture
def observe_land():
    return _observe_land
