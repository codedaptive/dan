"""Build isolated zone dependencies for one test."""
import sys
from dataclasses import replace
from functools import partial
from pathlib import Path
from types import SimpleNamespace

from dan.fakes.ccjin import FakeJin
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.git import FakeGit
from dan.fakes.launchd import FakeLaunchctl
from dan.fakes.proc import FakeProc
from dan.fakes.wuji import FakeWuji
from dan.paths.env_name import env_name
from dan.paths.program_name import program_name


def fake_tree(files, base, content):
    for name, text in content.items():
        files.ensure_folder((base / name).parent)
        files.write_atomic(base / name, text)
    return base


def _slot_stand_in(proc, call):
    """`codeteam-slot --always -- <argv>` that takes no slot: argv runs through proc's programs, and a program it does
    not know exits 2 with the slot's own refusal line, as the real slot does."""
    from dan.model.process import Result

    inner = call.argv[3:]
    if not inner or inner[0] not in proc.programs:
        name = inner[0] if inner else ""
        return 0, Result(2, stderr=f"{program_name('codeteam-slot')}: --always: no real {name} on PATH or in "
                                   "~/.local/bin outside codeteam-slot wrappers\n".encode())
    return proc.programs[inner[0]](replace(call, argv=inner))


def _zone_child(ports, call):
    """The python child a fallback starts, run in this process: bin/zone-fallback runs fallback_child with its output
    appended to the job log, as the real child's start_job log does; bin/zone-tool test runs cmd_test with its
    output returned."""
    from contextlib import redirect_stderr, redirect_stdout
    from io import StringIO

    from dan.model.process import Result
    from dan.zone.cmd_test_run import cmd_test
    from dan.zone.run_here import fallback_child

    child = replace(ports, env=dict(call.env))
    out, err = StringIO(), StringIO()
    if call.argv[1:2] == (ports.fallback,):
        q, ticket = Path(call.argv[2]), call.argv[3]
        with redirect_stdout(out), redirect_stderr(out):
            rc = fallback_child(str(q), ticket, list(call.argv[4:]), ports=child)
        ports.files.append(q / f"{ticket}.log", out.getvalue(), mode=0o600)
        return 0, Result(rc)
    if call.argv[1:3] != (str(ports.root / "bin/zone-tool"), "test"):
        return 0, Result(2, stderr=f"python: no stand-in for {call.argv[1:]}\n".encode())
    with redirect_stdout(out), redirect_stderr(err):
        rc = cmd_test(list(call.argv[3:]), ports=child)
    return 0, Result(rc, out.getvalue().encode(), err.getvalue().encode())


def fake_ports(folder, env, rules, bundle, *, shared=None):
    if shared is None:
        clock = FakeClock(1600000000)
        files = FakeFiles(folder, clock=clock)
        git = FakeGit(clock, files=files)
        proc = FakeProc(clock, cwd=str(folder), env=env)
    else:
        clock, files, git, proc = shared.clock, shared.files, shared.git, shared.proc
    git.init(str(folder))
    slot = str(folder / "fake-slot-bin/codeteam-slot")
    proc.programs[slot] = partial(_slot_stand_in, proc)

    def tree_cpu(pid):
        return {pid: 0.0} if proc.pid_alive(pid) else None

    def expand(path):
        return str(Path(ports.env["HOME"]) / path[2:]) if str(path).startswith("~/") else path

    ports = bundle(
        files=files, clock=clock, proc=proc, git=git, wuji_git=git, guarded_git=git, jin=FakeJin(clock, {}, proc=proc), wuji=FakeWuji(clock),
        launchd=shared.launchd if shared is not None else FakeLaunchctl(clock),
        rules=rules(files), tree_cpu=tree_cpu, env=env, cwd=folder, root=folder, home=folder,
        uid=501, pid=42, cpu_count=4, system="Darwin", load=lambda: 1,
        usage=lambda: SimpleNamespace(ru_utime=0, ru_stime=0), expand=expand,
        which=lambda name, path=None: slot if name == "codeteam-slot" else None,
        matches=lambda root, pattern: files.glob(pattern, root_dir=root),
        nonce=lambda size: "ab" * size, fallback=str(folder / "bin/zone-fallback"),
    )
    proc.programs.setdefault(sys.executable, partial(_zone_child, ports))
    return ports


class Checkout:
    """Keep the fake working directory and Git's view of a source edit together."""

    def __init__(self, ports, sources):
        self.ports = ports
        self.root = ports.cwd
        self.repo = str(self.root)
        self.files = ports.files
        self.git = ports.git
        self.files.ensure_folder(self.root / ".git")
        for name, text in sources.items():
            self.write(name, text)
        self.git.stage(self.repo)
        self.git.commit(self.repo, "initial")

    def write(self, name, text):
        fake_tree(self.files, self.root, {name: text})
        self.git.working(self.repo).files[name] = text.encode()

    def remove(self, name):
        self.files.remove(self.root / name)
        del self.git.working(self.repo).files[name]

    def read(self, name):
        return self.files.read_text(self.root / name)

    def run(self, command, *args, group=None):
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO

        out, err = StringIO(), StringIO()
        env = dict(self.ports.env)
        if group:
            env["GROUP"] = group
        with redirect_stdout(out), redirect_stderr(err):
            code = command(list(args), ports=replace(self.ports, env=env))
        return SimpleNamespace(returncode=code, stdout=out.getvalue(), stderr=err.getvalue())


class QueueRunner:
    """A queue consumer driven by scheduled ticks. All jobs run on the checkout's fake process table."""

    def __init__(self, checkout):
        self.repo = checkout
        self.p = checkout.ports
        self.queue = self.p.queue
        self.state = self.queue.parent / "queue-runner.json"
        self.starts = 0
        self.p.proc.programs["kick"] = self.launch

    def launch(self, call):
        from dan.model.process import Result

        assert call.argv == ("kick", "kickstart") and call.new_session
        assert call.env[env_name("CODETEAM_QUEUE_DIR")] == str(self.queue)
        self.starts += 1
        self.p.files.lock(self.queue / ".runner.lock")
        self.beat()
        return 0, Result(0)

    def beat(self, age=0):
        import json

        state = dict(used=2, budget=4, swap=1, swap_max=8, swap_hold=False)
        if age is not None:
            state["beat"] = self.p.clock.now() - age
        self.p.files.write_atomic(self.state, json.dumps(state))

    def jobs(self):
        import json

        if not self.p.files.exists(self.queue):
            return {}
        return {name[:-5]: job for name in self.p.files.list_folder(self.queue)
                if name.endswith(".json") and "ticket" in (job := json.loads(self.p.files.read_text(self.queue / name)))}

    def save(self, job, **changes):
        import json

        job.update(changes)
        self.p.files.write_atomic(self.queue / (job["ticket"] + ".json"), json.dumps(job), mode=0o600)

    def tick(self, broken=False):
        import json

        from dan.model.job_child_env import job_child_env

        for job in self.jobs().values():
            if job["state"] != "queued":
                continue
            if broken:
                self.save(job, state="broken", reason="runner failed", exit=3)
                continue
            self.save(job, state="running", started=self.p.clock.now())
            result = self.p.proc.run(job["command"], env=job_child_env(job, self.p.env)[0])
            verdict = "FAIL" if result.returncode else "PASS"
            self.p.files.write_atomic(job["record"], json.dumps(dict(result=verdict, exit=result.returncode)))
            self.p.files.write_atomic(self.queue / (job["ticket"] + ".log"), result.stdout)
            self.save(job, state="done", result=verdict, exit=result.returncode, finished=self.p.clock.now(), env={})


def sample_checkout(zone_ports):
    from dan.model.process import Result

    zone_ports.env = {}

    def shell(call):
        echo, separator, status = call.argv[-1].rpartition("exit ")
        if not separator:
            echo, status = call.argv[-1], "0"
        return 0, Result(int(status), (echo.removeprefix("echo ").rstrip("; ") + "\n").encode() if echo else b"")

    zone_ports.proc.programs["sh"] = shell
    return Checkout(zone_ports, {"pk/A/test_a.py": "test\n", "pk/A/Package.swift": "// package\n",
                                 "pk/B/test_b.py": "test\n"})
