"""Tool selection and exec arguments. Ungated commands never load the queue."""
import os
from pathlib import Path

from dan.buildq.slot.worktree import build_worktree
from dan.buildq.read_json import read_json
from dan.paths.queue import queue_path
from dan.model.errors import ToolNotFound


def jobs_per_slot(env):
    return int(env.get("CODETEAM_JOBS_PER_SLOT", "").strip() or "4")


GATED = {
    "ccjin": {"prove", "tests-for"},
    "swift": {"build", "test", "run"},
    # check/c/clippy run straight away, never queued behind builds and tests (Bob, 2026-12-01, creator hotfix).
    "cargo": {"build", "b", "test", "t", "run", "r", "bench"},
}


def real_tool(ports, name):
    dirs = ports.env.get("PATH", "").split(os.pathsep) + [str(ports.home / ".cargo" / "bin")]
    for d in dirs:
        if not d or ports.files.resolve(d) == (ports.root / "bin"):
            continue
        p = Path(d) / name
        if ports.files.executable(p) and not is_slot_wrapper(ports, p):
            return str(p)
    raise ToolNotFound(f"codeteam-slot: no real {name} on PATH outside codeteam-slot wrappers")


def is_slot_wrapper(ports, p):
    """Another checkout's wrapper: execing it would exec this client again, and two wrapper folders on PATH would
    exec each other forever. Each committed bin/swift, bin/cargo and bin/xcodebuild has the line
    `exec "$(dirname "$0")/codeteam-slot" <tool> "$@"`, so its text names codeteam-slot and wrappers already
    deployed from older checkouts are caught with no marker; the real tools checked (Xcode's /usr/bin/swift and
    xcodebuild, rustup's cargo and rustc) do not contain that text. A file that cannot be read is taken as a real
    tool, so the wrapper never crashes on it."""
    resolved = ports.files.resolve(p)
    if resolved.name == "codeteam-slot":
        return True
    try:
        return b"codeteam-slot" in ports.files.read_bytes(resolved, limit=4096)
    except OSError:
        return False


# A run that only asks for information builds nothing, so it takes no turn. xcodebuild has no subcommand: a run
# builds or tests unless it carries one of these (2026-10-28). No cargo run with --version, -V or --help before its
# `--` builds: a built-in subcommand prints help or rejects the flag, an external one such as clippy answers it. The
# arguments after `--` go to the built program, so `cargo run -- --version` still builds.
XCODEBUILD_INFO = {"-list", "-version", "-showsdks", "-showBuildSettings", "-showdestinations", "-showTestPlans",
                   "-resolvePackageDependencies", "-help", "-usage", "-license", "-checkFirstLaunchStatus",
                   "-runFirstLaunch", "-find-executable", "-find-library", "-showBuildTimingSummary"}
CARGO_INFO = {"--version", "-V", "--help"}


def gated(name, args):
    if name == "xcodebuild":
        return not any(a in XCODEBUILD_INFO for a in args)
    if name == "cargo" and any(a in CARGO_INFO for a in (args[:args.index("--")] if "--" in args else args)):
        return False
    return subcommand(name, args) in GATED.get(name, set())


def subcommand(name, args):
    for a in args:
        if a.startswith("+") and name == "cargo":     # cargo +toolchain
            continue
        if not a.startswith("-"):
            return a
    return ""


def cargo_target(ports):
    """A team that sets CODETEAM_CARGO_TARGET=1 builds Rust into <worktree>/cargo-target, the folder codeteam's
    warm clones into new worktrees and its sweep empties when a worktree goes idle (2026-10-31: tessera's builds
    went to target/, which neither knows, and 30 of them filled the disk). Set only when nothing chose one."""
    if ports.env.get("CODETEAM_CARGO_TARGET") == "1" and not ports.env.get("CARGO_TARGET_DIR"):
        top = build_worktree(ports)
        if top:
            ports.env["CARGO_TARGET_DIR"] = os.path.join(top, "cargo-target")


def request_folder(top):
    """True when top is a request folder, <root>/wo/<zone>/<order> under a team-* root: its cargo builds run with
    CARGO_INCREMENTAL=0 whatever the manifest says (docs/design/SPEC-cargo-incremental-2026-11-28.md, 1.2)."""
    if not top:
        return False
    wo = Path(top).parent.parent
    return wo.name == "wo" and wo.parent.name.startswith("team-")


def with_jobs(ports, name, args):
    """The tool's own parallelism flag, added when the caller gave none."""
    if name == "cargo":
        ports.env.setdefault("CARGO_BUILD_JOBS", str(jobs_per_slot(ports.env)))
        return args
    if name == "swift" and args and args[0] in GATED["swift"] and not any(a == "-j" or a.startswith("-j") or a == "--jobs" for a in args):
        return [args[0], "-j", str(jobs_per_slot(ports.env)), *args[1:]]
    if name == "xcodebuild" and "-jobs" not in args:
        return [*args, "-jobs", str(jobs_per_slot(ports.env))]
    return args


def _admitted_proof(ports):
    """An async proof already owns its runner slot. Other nested tools still need admission."""
    ticket = ports.env.get("CODETEAM_BUILDQ_TICKET")
    if not ticket or Path(ticket).name != ticket:
        return False
    q = queue_path(ports.env, ports.expand, lambda: ports.root)
    job = read_json(ports.files, q / f"{ticket}.json") or {}
    return (job.get("state") == "running" and job.get("jin2") is True
            and job.get("pid") in (None, ports.pid))


def command(ports, name, args):
    tool = ports.env.get("ZONE_CCJIN") if name == "ccjin" else None
    if not tool or not os.path.isabs(tool) or is_slot_wrapper(ports, Path(tool)):
        tool = real_tool(ports, name)
    if gated(name, args):
        args = with_jobs(ports, name, args)
    if name == "cargo":
        cargo_target(ports)
        if request_folder(build_worktree(ports)):
            ports.env["CARGO_INCREMENTAL"] = "0"
    argv = [tool, *args]
    watch = name == "xcodebuild" and gated(name, args)
    if watch:
        argv = [ports.python, str((ports.root / "bin") / "buildq" / "slot" / "xcodebuild_watch.py"), *argv]
    held = ports.env.get("CODETEAM_SLOT_HELD") or ports.env.get("CODETEAM_BUILDQ_TICKET")
    if not gated(name, args) or (held and (name != "ccjin" or _admitted_proof(ports))):
        return argv
    from dan.buildq.slot.admission import wait_for_turn
    jf = wait_for_turn(ports, name, args)
    ports.env["CODETEAM_SLOT_HELD"] = "1"
    if jf:
        # An exec, not a child of this process: the pid the slot job file names lives until the build ends. The tool's
        # path stays on the command line, so ps shows the tool (the runner's check that the pid still runs it), and
        # the process stops reading as codeteam-slot, which moot's idle watch counts as waiting for a slot.
        flag = ["--watch"] if watch else []
        argv = [ports.python, str((ports.root / "bin") / "buildq" / "slot" / "run_tool.py"), str(jf), *flag, tool, *args]
    return argv
