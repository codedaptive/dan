import os
import shlex

from zone_guard.config import PKG_ROUTE
from zone_guard.deny import deny
from zone_guard.jin_team import jin_team

_CARGO_VALUED = {"-C", "--config", "-Z", "--color"}
_GO_VALUED = {"-C"}
_NPM_VALUED = {"--prefix", "-w", "--workspace"}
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


def _npm(cmd, args):
    ops = _operands(args, _NPM_VALUED)
    if ops[:1] == ["test"]:
        return "npm test"
    return f"npm {ops[0]} test" if ops[:2] in (["run", "test"], ["run-script", "test"]) else None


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
            return f"{cmd} -m pytest" if module == "pytest" and _pytest_runs(rest) else None
        i += 2 if a in _PYTHON_VALUED else 1
    return None


_RUNNERS = {
    "cargo": _cargo,
    "go": lambda cmd, args: "go test" if _first_is(args, "test", _GO_VALUED) else None,
    "swift": lambda cmd, args: "swift test" if _first_is(args, "test") else None,
    "xcodebuild": _xcodebuild,
    "pytest": _pytest,
    "npm": _npm,
    "npx": lambda cmd, args: "npx vitest" if _first_is(args, "vitest", _NPX_VALUED) else None,
    "vitest": lambda cmd, args: "vitest",
    "bun": lambda cmd, args: "bun test" if _first_is(args, "test") else None,
    "make": _make,
    "gmake": _make,
}


def tests_via_jin_refusal(words: list[str]) -> None:
    """Raises Denied (PKG_ROUTE) when words, one segment's command words after strip_prefix, run a test runner
    directly; its text names the ccjin form to run instead."""
    cmd = os.path.basename(words[0])
    runner = _RUNNERS.get(cmd) or (_python if cmd.startswith("python") else None)
    label = runner(cmd, words[1:]) if runner else None
    if not label:
        return
    use = (f"ccjin run -- {shlex.join(words)}" if cmd not in ("make", "gmake") and jin_team()
           else "make zone-test-one DIR=<package>")
    deny(f"{PKG_ROUTE}`{label}` runs tests outside ccjin; run `{use}`")
