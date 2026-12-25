"""Tool selection and exec arguments. Ungated commands never load the queue."""
import os
from pathlib import Path

from dan.buildq.process_table import process_table
from dan.buildq.slot.is_slot_wrapper import is_slot_wrapper
from dan.buildq.slot.real_tool_on_path import real_tool_on_path
from dan.buildq.slot.slot_always import SlotAlways
from dan.buildq.slot.worktree import build_worktree
from dan.model.errors import ToolNotFound
from dan.paths.held_ticket import held_ticket
from dan.paths.queue import queue_path
from dan.paths.ticket_env import TicketEnv


def jobs_per_slot(env):
    return int(env.get("CODETEAM_JOBS_PER_SLOT", "").strip() or "4")


GATED = {
    "ccjin": {"prove", "tests-for"},
    "swift": {"build", "test", "run"},
    # check/c/clippy run straight away, never queued behind builds and tests (Bob, 2026-12-01, creator hotfix).
    "cargo": {"build", "b", "test", "t", "run", "r", "bench"},
}


def real_tool(ports, name):
    tool = real_tool_on_path(
        ports.files, name,
        ports.env.get("PATH", "") + os.pathsep + str(ports.home / ".cargo" / "bin"),
        skip=(ports.root / "bin",),
    )
    if tool is None:
        raise ToolNotFound(f"codeteam-slot: no real {name} on PATH outside codeteam-slot wrappers")
    return tool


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


def _admitted_proof(ports, q):
    job = held_ticket(ports.env, q, ports.files, ports.proc, ports.pid, lambda: process_table(ports.proc))
    if job and (job.get(SlotAlways.JOB_FLAG) is True or job.get("fallback") is True):
        return True
    runner = ports.env.get(TicketEnv.RUNNER_TICKET)
    if not runner:
        return False
    if ports.env.get(TicketEnv.TICKET, runner) != runner:
        job = held_ticket(
            {TicketEnv.RUNNER_TICKET: runner}, q, ports.files, ports.proc, ports.pid, lambda: process_table(ports.proc)
        )
    return bool(job and job.get("jin2") is True)


def _inherited(ports, name):
    if TicketEnv.TICKET not in ports.env and TicketEnv.RUNNER_TICKET not in ports.env:
        return False
    q = queue_path(ports.env, ports.expand, lambda: ports.root)
    if name == "ccjin":
        return _admitted_proof(ports, q)
    return held_ticket(ports.env, q, ports.files, ports.proc, ports.pid, lambda: process_table(ports.proc)) is not None


def _tool(ports, name):
    tool = ports.env.get("ZONE_CCJIN") if name == "ccjin" else None
    if not tool or not os.path.isabs(tool) or is_slot_wrapper(ports.files, Path(tool)):
        return real_tool(ports, name)
    return tool


def command(ports, name, args):
    tool = _tool(ports, name)
    needs_slot = gated(name, args)
    if needs_slot:
        args = with_jobs(ports, name, args)
    if name == "cargo":
        cargo_target(ports)
        if request_folder(build_worktree(ports)):
            ports.env["CARGO_INCREMENTAL"] = "0"
    argv = [tool, *args]
    watch = name == "xcodebuild" and needs_slot
    if watch:
        argv = [ports.python, str((ports.root / "bin") / "buildq" / "slot" / "xcodebuild_watch.py"), *argv]
    if not needs_slot or _inherited(ports, name):
        return argv
    from dan.buildq.slot.admission import wait_for_turn
    jf = wait_for_turn(ports, name, args, binary=tool)
    ports.env[TicketEnv.HELD] = "1"
    if jf:
        ports.env[TicketEnv.TICKET] = jf.stem
        flag = ["--watch"] if watch else []
        argv = [ports.python, str((ports.root / "bin") / "buildq" / "slot" / "run_tool.py"), str(jf), *flag, tool, *args]
    return argv
