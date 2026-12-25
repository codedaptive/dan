import os
import shlex

from dan.hooks.words.cargo_subcommand import cargo_subcommand
from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.argument_commands import argument_commands
from dan.hooks.zone_guard.cargo_alias import cargo_alias
from dan.hooks.zone_guard.jin_off_refusal import jin_off_refusal
from dan.hooks.zone_guard.jin_team import refuse_direct_run
from dan.hooks.zone_guard.launch_folders import launch_folders
from dan.hooks.zone_guard.launcher_command import launcher_command
from dan.hooks.zone_guard.npx_command import npx_command
from dan.hooks.zone_guard.package_script import package_script
from dan.hooks.zone_guard.parallel_command import parallel_command
from dan.hooks.zone_guard.reparsed_config import reparsed_config
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites
from dan.hooks.zone_guard.substitution_spans import substitution_spans

_GO_VALUED = {"-C"}
_SWIFT_VALUED = {"--package-path", "--scratch-path", "--build-path", "-c", "--configuration"}
_NPX_VALUED = {"-p", "--package"}
_XCODE_VALUED = {"-scheme", "-project", "-workspace", "-destination", "-configuration", "-sdk", "-target",
                 "-testPlan", "-derivedDataPath", "-resultBundlePath", "-only-testing", "-skip-testing"}
_XCODE_TEST = {"test", "test-without-building"}
_MAKE_VALUED = {"-C", "--directory", "-f", "--file", "--makefile", "-I", "--include-dir", "-o", "--old-file",
                "--assume-old", "-W", "--what-if", "--new-file", "--assume-new"}
_MAKE_DRY = {"-n", "--dry-run", "--just-print", "--recon", "-q", "--question"}
_MAKE_WRAPPERS = {"test-one", "test-one-no-features", "test-repeat"}
_PYTHON_VALUED = {"-X", "-W", "-Q"}
_PYTEST_INFO = {"--version", "-V", "--help", "-h"}


def _operands(args, valued=frozenset()):
    """args without their options and the values of the options in valued."""
    out, skip = [], False
    for a in args:
        if skip:
            skip = False
        elif a.startswith(("-", "+")):
            skip = a in valued
        else:
            out.append(a)
    return out


def _first_is(args, sub, valued=frozenset()):
    return _operands(args, valued)[:1] == [sub]


def _cargo(cmd, args):
    sub = cargo_subcommand(args)
    return f"cargo {sub}" if sub in ("test", "nextest") else None


def _xcodebuild(cmd, args):
    return "xcodebuild test" if _XCODE_TEST & set(_operands(args, _XCODE_VALUED)) else None


def _make(cmd, args):
    if _MAKE_DRY & set(args):
        return None
    wrapped = [t for t in _operands(args, _MAKE_VALUED) if "=" not in t and t in _MAKE_WRAPPERS]
    return f"make {wrapped[0]}" if wrapped else None


def _pytest_runs(rest):
    return not (rest and set(rest) <= _PYTEST_INFO)


def _pytest(cmd, args):
    return "pytest" if _pytest_runs(args) else None


def _python(cmd, args):
    i = 0
    while i < len(args) and args[i].startswith("-") and args[i] not in ("-c", "-", "--"):
        a = args[i]
        if a.startswith("-m"):
            module, rest = (a[2:], args[i + 1:]) if len(a) > 2 else ("".join(args[i + 1:i + 2]), args[i + 2:])
            if module == "unittest":
                return f"{cmd} -m unittest"
            return f"{cmd} -m pytest" if module == "pytest" and _pytest_runs(rest) else None
        i += 2 if a in _PYTHON_VALUED else 1
    return None


_RUNNERS = {
    "cargo": _cargo,
    "go": lambda cmd, args: "go test" if _first_is(args, "test", _GO_VALUED) else None,
    "swift": lambda cmd, args: "swift test" if _first_is(args, "test", _SWIFT_VALUED) else None,
    "xcodebuild": _xcodebuild,
    "pytest": _pytest,
    "py.test": _pytest,
    "npm": package_script,
    "pnpm": package_script,
    "yarn": package_script,
    "bun": package_script,
    "npx": lambda cmd, args: "npx vitest" if _first_is(args, "vitest", _NPX_VALUED) else None,
    "vitest": lambda cmd, args: "vitest",
    "make": _make,
    "gmake": _make,
}


def _refuse(ctx, label, cwd, words):
    if not refuse_direct_run(ctx, cwd, words):
        deny(f"{PKG_ROUTE}`{label}` runs tests outside ccjin; run `make zone-test-one DIR=<package>`")


def _rewritten_alone(line):
    """Whether `line` is one command whose program word the shell rewrites: the checks of parallel's own words
    (inner_git) judge what that word may run, stdin included, so their refusal is the one given."""
    commands, _ = argument_commands(line)
    return len(commands) == 1 and bool(commands[0][2]) and shell_rewrites(commands[0][2][0])


def _parallel(ctx, words, cwd, envs, packages_only):
    lines = parallel_command(words[1:], packages_only)
    if lines is None:
        deny(f"{PKG_ROUTE}The guard cannot tell what `parallel` runs; run the command directly "
             "or give `parallel` an explicit command and only options the guard recognizes.")
    _, inners = substitution_spans(" ".join(words[1:]))
    for line in lines:
        with reparsed_config(ctx, "" if line in inners or _rewritten_alone(line) else line):
            ctx.check_command(ctx, line, cwd, packages_only, envs)


def tests_via_jin_refusal(ctx, words: list[str], cwd: str | None, envs: dict[str, str],
                          packages_only: bool = True) -> None:
    jin_off_refusal(ctx, words, cwd)
    cmd = os.path.basename(words[0])
    if cmd == "cargo":
        words = cargo_alias(ctx, words, cwd, envs)
    if ((cmd == "ccjin" and _first_is(words[1:], "run"))
            or (cmd == "cargo" and cargo_subcommand(words[1:]) == "bench")):
        refuse_direct_run(ctx, cwd, words)
        return None
    if cmd == "parallel":
        return _parallel(ctx, words, cwd, envs, packages_only)
    launched, folder = npx_command(words[1:]) if cmd == "npx" else (launcher_command(cmd, words[1:]), None)
    if isinstance(launched, list):
        for here in launch_folders(ctx, folder, cwd) if launched else ():
            ctx.check_command(ctx, shlex.join(launched), here, packages_only, envs)
        return None
    runner = _RUNNERS.get(cmd) or (_python if cmd.startswith("python") else None)
    label = launched or (runner(cmd, words[1:]) if runner else None)
    if label:
        _refuse(ctx, label, cwd, words)
    return None
