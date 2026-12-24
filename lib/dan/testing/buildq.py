"""Queue test data and deterministic operating system state."""
import json
import sys
from contextlib import contextmanager
from functools import partial
from pathlib import Path

from dan.model.errors import InstallFailed
from dan.model.process import Result
from dan.paths.env_name import env_name


def queue_services(folder):
    from dan.fakes.ccjin import FakeJin
    from dan.fakes.clock import FakeClock
    from dan.fakes.files import FakeFiles
    from dan.fakes.git import FakeGit
    from dan.fakes.launchd import FakeLaunchctl
    from dan.fakes.panes import FakePanes
    from dan.fakes.proc import FakeProc
    from dan.buildq.slot.write_stream import write_stream

    class ReadyIndex:
        def ready(self, folder: str) -> bool:
            return True

    def expand(value):
        path = Path(value)
        return folder.joinpath(*path.parts[1:]) if path.parts[:1] in (("~",), ("~builder",)) else path

    clock = FakeClock(1_800_000_000)
    files = FakeFiles(folder, clock=clock)
    jobs = FakeLaunchctl(clock)
    jobs.files = files
    proc = FakeProc(clock, files=files)
    return dict(files=files, clock=clock, proc=proc, launchd=jobs, git=FakeGit(clock),
                jin=FakeJin(clock, {}, proc=proc), ting_index=ReadyIndex(),
                panes=FakePanes(clock), root=folder / "checkout", home=folder, cwd=folder,
                expand=expand, emit=partial(print, flush=True), report=lambda message: print(message, file=sys.stderr, flush=True),
                write_stream=write_stream,
                pid=4242, uid=1234, cores=8, priority=0, env={}, ticket_suffix=lambda: "abc123")


def job(ticket, team="team-moot", state="queued", submitted=1, **fields):
    return {"ticket": ticket, "team": team, "state": state, "kind": "run", "class": "dev",
            "key": "k-" + ticket, "command": [], "submitted": submitted, "cost": 1,
            "tool": "unused", "record": None, "env": {}, "worktree": f"/tmp/wt-{ticket}", **fields}


@contextmanager
def locked(files, path):
    token = files.lock(path)
    try:
        yield token
    finally:
        files.unlock(token)


def child(proc, code, duration=0):
    proc.programs["test-child"] = lambda call: (duration, Result(code))
    return proc.start_job(["test-child"], stream=False)


def held_slot(ports, queue, ticket="parent"):
    ports.pid = child(ports.proc, 0, 60)
    ports.files.ensure_folder(queue)
    now = ports.clock.now()
    ports.files.write_atomic(queue / f"{ticket}.json", json.dumps(
        {"state": "running", "kind": "slot", "pid": ports.pid, "submitted": now, "started": now}))
    ports.env.update({env_name("CODETEAM_QUEUE_DIR"): str(queue), env_name("CODETEAM_SLOT_TICKET"): ticket})


def installation(ports, label, answers):
    from dan.model.jobs import old_label
    service = ports.launchd
    if 0 in answers.get("prints", ()):
        refused = old_label(label) if label.startswith("com.codeteam.") else label
        service.loaded[refused] = object()
        service.refuse_unload.add(refused)
    service.bootstrap_errors = [message for code, message in answers.get("bootstraps", ()) if code]
    return service


def install_message(install, ports, fails):
    """An install returns a confirmation or raises the refusal the program will print."""
    try:
        message = install(ports)
    except InstallFailed as error:
        assert fails
        return str(error)
    assert not fails
    return message


def observe_retirement(ports, plist):
    seen = []
    retire = ports.launchd.retire_old_label

    def observe(label, agents):
        seen.append(ports.files.exists(plist))
        return retire(label, agents)

    ports.launchd.retire_old_label = observe
    return seen


class Snapshots:
    """Time Machine listing and deletion on one simulated volume."""
    def __init__(self, listing, refuse=()):
        self.rows = listing.splitlines()
        self.refuse = set(refuse)
        self.calls = []

    def __call__(self, call):
        self.calls.append(list(call.argv))
        _, verb, target = call.argv
        if verb == "listlocalsnapshotdates":
            assert target == "/"
            return 0, Result(0, "\n".join(self.rows).encode())
        assert verb == "deletelocalsnapshots"
        if target not in self.rows or target in self.refuse:
            return 0, Result(1, stderr=b"Failed to delete local snapshot")
        self.rows.remove(target)
        return 0, Result(0)


def process_listing(proc):
    """Project the fake process table onto the three ps views read by the queue."""
    def listing(call):
        alive = {pid: row for pid, row in proc.processes.items() if proc.pid_alive(pid)}
        if "-p" in call.argv:
            row = alive.get(int(call.argv[-1]))
            return 0, Result(0, " ".join(row.invocation.argv).encode()) if row else Result(1)
        suffix = " 0:00.00" if "time=" in call.argv[-1] else ""
        rows = [f"{pid} {row.parent}{suffix}" for pid, row in alive.items()]
        return 0, Result(0, "\n".join(rows).encode())
    proc.programs["ps"] = listing


class QueueWorld:
    """A scratch queue whose zone jobs finish when their fake processes exit."""

    def __init__(self, ports):
        self.ports = ports
        self.q = ports.root / "run/queue"
        self.conf = self.q.parent / "queue.toml"
        self.history = self.q.parent / "queue-history.jsonl"
        self.beat = self.q.parent / "queue-runner.json"
        self.files = ports.files
        self.files.ensure_folder(self.q, private=True)
        self.marks = {}
        ports.proc.programs["zone-tool"] = self.execute
        ports.proc.programs["sleep"] = lambda call: (float(call.argv[1]), Result(0))
        process_listing(ports.proc)

    def execute(self, invocation):
        ticket = invocation.env[env_name("CODETEAM_BUILDQ_TICKET")]
        self.marks.setdefault(ticket, []).append(invocation)
        return 60, Result(0)

    def put(self, ticket, cls="dev", **overrides):
        row = job(ticket, **{"team": "team-a", "class": cls, "tool": "zone-tool", "cost": None,
                  "submitted": self.ports.clock.now(), "env": {"FOO": "bar"}, "command": [ticket],
                  "record": str(self.q.parent / f"{ticket}.record"), "session": "one", "started": None,
                  "finished": None, "pid": None, "estimated_start": None, "warm_lock": None, "test_flags": [],
                  "record_mtime": None, "exit": None, "result": None, "reason": None, "fallback": False,
                  "position": None, **overrides})
        self.write(self.q / f"{ticket}.json", row)
        return row

    def write(self, path, row):
        self.files.write_atomic(path, json.dumps(row), mode=0o600)

    def read(self, ticket):
        return json.loads(self.files.read_text(self.q / f"{ticket}.json"))

    def finish(self, ticket, result="PASS"):
        row = self.read(ticket)
        self.write(row["record"], {"result": result, "exit": int(result != "PASS"), "seconds": 1, "cpu_seconds": 1})
        self.ports.proc.processes[row["pid"]].ends = self.ports.clock.monotonic()

    def running(self):
        return sorted(p.stem for p in self.files.glob(self.q, "*.json") if self.read(p.stem).get("state") == "running")
