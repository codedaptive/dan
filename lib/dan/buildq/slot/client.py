"""Tool selection and exec arguments. Ungated commands never load the queue."""
import os
from pathlib import Path

from dan.buildq.slot.ccjin_info import CCJIN_INFO
from dan.buildq.slot.declared_levels import declared_levels
from dan.buildq.slot.env_caps import ENV_CAPS
from dan.buildq.slot.jin_off import jin_off
from dan.buildq.slot.served import Served
from dan.buildq.slot.worktree import build_worktree
from dan.buildq.slot.real_tool import real_tool
from dan.paths.env_name import env_name


def jobs_per_slot(env):
    return int(env.get(env_name("CODETEAM_JOBS_PER_SLOT"), "").strip() or "4")


GATED = {
    "ccjin": {"prove", "tests-for"},
    "swift": {"build", "test", "run"},
    "cargo": {"build", "b", "test", "t", "run", "r", "bench", "check", "c", "clippy"},
    "cctao": {"check"},
}


XCODEBUILD_INFO = {"-list", "-version", "-showsdks", "-showBuildSettings", "-showdestinations", "-showTestPlans",
                   "-resolvePackageDependencies", "-help", "-usage", "-license", "-checkFirstLaunchStatus",
                   "-runFirstLaunch", "-find-executable", "-find-library", "-showBuildTimingSummary"}
INFO_FLAGS = {"--version", "-V", "--help"}


def _flags(args: list[str]) -> list[str]:
    return args[:args.index("--")] if "--" in args else args


def gated(name, args, levels=None):
    if name == "xcodebuild":
        return not any(a in XCODEBUILD_INFO for a in args)
    flags = _flags(args)
    if name in ("cargo", "cctao") and any(a in INFO_FLAGS for a in flags):
        return False
    verb = subcommand(name, args)
    if (name, verb) == ("ccjin", "tests-for") and CCJIN_INFO.intersection(flags):
        return False
    if name == "ccjin" and verb == "prove":
        if CCJIN_INFO.intersection(flags) or "--plan" in flags:
            return False
        named = _levels(flags)
        if levels and named and not any(level in levels for level in named):
            return False
    return verb in GATED.get(name, set())


def _levels(flags):
    named = []
    for i, a in enumerate(flags):
        if a.startswith("--level="):
            named.append(a[len("--level="):])
        elif a == "--level" and i + 1 < len(flags):
            named.append(flags[i + 1])
    return named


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
    if ports.env.get(env_name("CODETEAM_CARGO_TARGET")) == "1" and not ports.env.get("CARGO_TARGET_DIR"):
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
    for key in ENV_CAPS.get(name, ()):
        ports.env.setdefault(key, str(jobs_per_slot(ports.env)))
    if name == "swift" and args and args[0] in GATED["swift"] and not any(a == "-j" or a.startswith("-j") or a == "--jobs" for a in args):
        return [args[0], "-j", str(jobs_per_slot(ports.env)), *args[1:]]
    if name == "xcodebuild" and "-jobs" not in args:
        return [*args, "-jobs", str(jobs_per_slot(ports.env))]
    return args


def _estimate(ports, name: str, tool: str, args: list[str]) -> float | None:
    if name != "ccjin" or subcommand(name, args) != "prove" or "--full" in _flags(args):
        return None
    from dan.buildq.slot.plan_estimate import plan_estimate
    return plan_estimate(ports, tool, args)


def command(ports, name, args):
    line = jin_off(ports, name, args)
    if line:
        ports.report(line)
        raise Served(2)
    tool = real_tool(ports, name)
    levels = None
    if name == "ccjin" and subcommand(name, args) == "prove":
        levels = declared_levels(ports)
    needs_turn = gated(name, args, levels)
    from dan.buildq.slot.landing_build_path import landing_build_path
    args = landing_build_path(ports.env, name, args, lambda: build_worktree(ports))
    if needs_turn:
        args = with_jobs(ports, name, args)
    if name == "cargo":
        cargo_target(ports)
        if request_folder(build_worktree(ports)):
            ports.env["CARGO_INCREMENTAL"] = "0"
    argv = [tool, *args]
    watch = name == "xcodebuild" and needs_turn
    if watch:
        argv = [ports.python, str((ports.root / "bin") / "buildq" / "slot" / "xcodebuild_watch.py"), *argv]
    if not needs_turn:
        return argv
    from dan.buildq.slot.held_ticket import held_ticket
    if held_ticket(ports):
        return argv
    from dan.buildq.slot.admission import wait_for_turn
    jf = wait_for_turn(ports, name, args, binary=tool, estimate=_estimate(ports, name, tool, args))
    ports.env[env_name("CODETEAM_SLOT_HELD")] = "1"
    if jf is not None:
        ports.env[env_name("CODETEAM_SLOT_TICKET")] = jf.stem
        flag = ["--watch"] if watch else []
        argv = [ports.python, str((ports.root / "bin") / "buildq" / "slot" / "run_tool.py"), str(jf), *flag, tool, *args]
    return argv
