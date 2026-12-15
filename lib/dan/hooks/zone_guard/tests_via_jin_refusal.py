from functools import partial
import os
import re
import shlex

from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.jin_team import jin_team, refuse_direct_run
from dan.hooks.zone_guard.launcher_command import launcher_command
from dan.hooks.zone_guard.package_script import package_script
from dan.hooks.zone_guard.parallel_command import parallel_command

_CARGO_VALUED = {"-C", "--config", "-Z", "--color", "--manifest-path", "--target-dir"}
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
    sub = _operands(args, _CARGO_VALUED)[:1]
    return f"cargo {sub[0]}" if sub in (["test"], ["nextest"]) else None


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


_outer = []


def _shell_word(word):
    """word as a shell word for the hint: as written when it holds only safe characters and `{...}` placeholders
    that brace expansion leaves alone, else quoted (shlex.quote)."""
    safe = re.fullmatch(r"(?:[\w@%+=:,./-]|\{[\w/]*\.?[\w/]*\})+", word)
    return word if safe else shlex.quote(word)


def _refuse(ctx, label, cmd, outer):
    refuse_direct_run(ctx)
    use = (f"ccjin run -- {' '.join(map(_shell_word, outer))}" if cmd not in ("make", "gmake") and jin_team(ctx)
           else "make zone-test-one DIR=<package>")
    deny(f"{PKG_ROUTE}`{label}` runs tests outside ccjin; run `{use}`")


def tests_via_jin_refusal(ctx, words: list[str], cwd: str | None, envs: dict[str, str],
                          packages_only: bool = True) -> None:
    """Raises Denied (PKG_ROUTE) when words, one segment's command words run from cwd under envs, run a test runner
    directly, or as the command of GNU parallel or of a launcher (launcher_command): their lines are judged by
    check_command from cwd under envs, parallel's packages_only, a launcher's with packages_only passed on; parallel
    is refused as `parallel` when parallel_command cannot tell what runs, a `{}` first word only under packages_only,
    as the lane's placeholder_program refuses it. Jin 2 requires prove. Otherwise the hint is `make zone-test-one` for make or gmake or a team
    without ccjin receipts (jin_team), else ccjin run with the outermost segment's words. Limit: only the literal
    words typed are judged; a command its inputs or the shell supply at run time (`$(...)` or `$X` as the command
    word, parallel's inputs, `{}` in a launcher's target, `env {}`, `sh -c {}`) is not."""
    check_command = ctx.check_command
    outer = _outer[0] if _outer else words
    cmd = os.path.basename(words[0])
    if ((cmd in ("ccjin", "cjin") and _first_is(words[1:], "run"))
            or (cmd == "cargo" and _first_is(words[1:], "bench", _CARGO_VALUED))):
        refuse_direct_run(ctx)
    if cmd == "parallel":
        lines = parallel_command(words[1:], packages_only)
        if lines is None:
            _refuse(ctx, "parallel", cmd, outer)
        for line in lines:
            _within(outer, partial(check_command, ctx), line, cwd, True, envs)
        return None
    launched = launcher_command(cmd, words[1:])
    if isinstance(launched, list):
        return _within(outer, partial(check_command, ctx), shlex.join(launched), cwd, packages_only, envs) if launched else None
    runner = _RUNNERS.get(cmd) or (_python if cmd.startswith("python") else None)
    label = launched or (runner(cmd, words[1:]) if runner else None)
    if label:
        _refuse(ctx, label, cmd, outer)
    return None


def _within(outer, judge, *args):
    _outer.append(outer)
    try:
        judge(*args)
    finally:
        _outer.pop()
