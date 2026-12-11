"""(ok, tail, shown) for DIR's check; reuse the latest clean result for the same tree, scope, command and checker."""
import os
import subprocess

from zone_tool._target_check_command import _target_check_command
from zone_tool.checker_identity import checker_identity
from zone_tool.check_could_not_run import CHECK_COULD_NOT_RUN
from zone_tool.git_dir import git_dir
from zone_tool.now import now
from zone_tool.run_group import test_group


def _check_paths(root, d):
    """DIR's paths, expanding root forms to sorted matches per non-empty CODETEAM_OWNS entry.

    None means empty owns at the root: pass no arguments to the command. An empty
    list means owns entries matched nothing: skip ZONE_CHECK_CMD rather than check everything.
    Non-root DIRs are returned as given.
    """
    import glob
    if (root / (d or ".")).resolve() != root.resolve():
        return [d]
    owns = [e for e in os.environ.get("CODETEAM_OWNS", "").split(":") if e]
    if not owns:
        return None
    return [m for e in owns for m in sorted(glob.glob(e, root_dir=root))]


def _check_command(root, d=None):
    """(argv, shown, text) for ZONE_CHECK_CMD with DIR's paths as shell positional arguments, else
    the product's `make check` with no arguments. Empty argv skips unmatched owns; None means
    no gate, including when ZONE_CHECK=0. text is the shell text the checker identity is taken from:
    ZONE_CHECK_CMD itself, or what `make -n` says `make check` would run.
    """
    import shlex
    if os.environ.get("ZONE_CHECK", "1") == "0":
        return None
    if os.environ.get("ZONE_CHECK_CMD"):
        paths = _check_paths(root, d)
        shown = os.environ["ZONE_CHECK_CMD"]
        if paths:
            shown += " " + shlex.join(paths)
        if paths == []:
            return [], shown, os.environ["ZONE_CHECK_CMD"]
        return (["sh", "-c", os.environ["ZONE_CHECK_CMD"] + ' "$@"', "zone-check", *(paths or [])], shown,
                os.environ["ZONE_CHECK_CMD"])
    r = subprocess.run(["make", "-n", "--no-print-directory", "check"], cwd=root, capture_output=True, text=True)
    if r.returncode == 0 or "No rule to make target" not in r.stderr:
        return ["make", "--no-print-directory", "check"], "make --no-print-directory check", r.stdout
    return None


def _run_command(root, d, base, target):
    """_check_command's answer with no target; with one, the cross check of base (the normalized DIR), or None
    (no gate) when ZONE_CHECK=0. A cross check's text is its shell-quoted argv and the toolchain `rustc -vV` reports
    in root."""
    if target is None:
        return _check_command(root, d)
    if os.environ.get("ZONE_CHECK", "1") == "0":
        return None
    argv, shown = _target_check_command(base, target)
    return argv, shown, shown + "\n" + _toolchain(root)


def _toolchain(root):
    """`rustc -vV` in root, or a placeholder when rustc is missing or fails."""
    try:
        r = subprocess.run(["rustc", "-vV"], cwd=root, capture_output=True, text=True)
    except FileNotFoundError:
        return "# rustc: none"
    return r.stdout if r.returncode == 0 else "# rustc: none"


def _verdict(root, r):
    """The check's verdict lines: the last non-empty line of stdout, then of stderr, then where its full output
    (stdout then stderr, overwritten on each run) is kept, beside the guard file in the worktree's git dir."""
    full = git_dir(root) / "codeteam-check-output.txt"
    full.write_text(r.stdout + r.stderr)
    lines = [next((l for l in reversed(out.splitlines()) if l.strip()), None) for out in (r.stdout, r.stderr)]
    return [l for l in lines if l is not None] + [f"zone-check: full output: {full}"]


def run_check(root, d, tree_hash, g, target=None):
    """(ok, tail, shown) for DIR's check; reuse the latest clean result for the same tree, scope, command and
    checker (checker_identity: the text and every file its words name, by path, contents and committed repo tree,
    except output-redirect targets).

    ZONE_CHECK_CMD receives DIR's paths as arguments; unmatched root owns is clean without
    running it. The command's environment carries DIR, and GROUP: the caller's, else this run's group.
    A target (a rustup triple) replaces ZONE_CHECK_CMD and `make check` with `cargo check --manifest-path
    <DIR>/Cargo.toml --all-targets --target <target>` through bin/cargo (the build queue), with no CODETEAM_OWNS
    expansion; its scope gains ` target=<target>`. ZONE_CHECK=0 still means no gate. ok None means no gate.
    A command that exits 5 could not run: ok is CHECK_COULD_NOT_RUN (falsy, not False) and no result is saved.
    When the command runs, tail is its verdict: the last non-empty line of its stdout, then of its stderr, then the
    path of its full output (codeteam-check-output.txt in the worktree's git dir, rewritten on each run of the command).
    """
    base = "." if (root / (d or ".")).resolve() == root.resolve() else d.rstrip("/")
    command = _run_command(root, d, base, target)
    if command is None:
        return None, [], None
    cmd, shown, text = command
    scope = base
    if scope == ".":
        scope += " owns=" + os.environ.get("CODETEAM_OWNS", "")
    # A GROUP can declare more targets (moot's Package.swift declares its integration and validation test targets
    # only for their GROUP), so a run whose group is not unit has that group in its scope: a clean check of one group
    # never answers for another (Orc-Moot #3982).
    if test_group() != "unit":
        scope += " group=" + test_group()
    # A cross check's clean result never answers a native check, or a check for another triple.
    if target is not None:
        scope += " target=" + target
    # One result per scope for this tree, command and checker: a lane that moves between DIRs, or between a DIR and
    # its zone, does not re-run a check it already passed on the same code with the same checker. Results for
    # other trees are dropped when one is saved.
    checker = checker_identity(root, text)
    checks = g.setdefault("checks", {})
    hit = checks.get(scope) or {}
    if hit.get("hash") == tree_hash and hit.get("cmd") == shown and hit.get("checker") == checker and hit.get("ok"):
        return True, [], shown
    if cmd:
        print(f"zone-test: type-check first: {shown}", flush=True)
        # With GROUP unset, the check gets the run's group (D617): moot's make check built every test group (unit,
        # integration, validation) before a unit run, three Xcode builds where one was needed.
        env = dict(os.environ, DIR=d or ".")
        env.setdefault("GROUP", test_group())
        r = subprocess.run(cmd, cwd=root, capture_output=True, text=True, env=env)
        tail = _verdict(root, r)
        if r.returncode == 5:
            return CHECK_COULD_NOT_RUN, tail, shown
        ok = r.returncode == 0
    else:
        ok, tail = True, ["zone-check: DIR=. matches none of CODETEAM_OWNS; nothing to check"]
    g["checks"] = {s: c for s, c in checks.items() if c.get("hash") == tree_hash}
    g["checks"][scope] = {"hash": tree_hash, "ok": ok, "time": now().isoformat(timespec="seconds"), "cmd": shown,
                         "checker": checker}
    return ok, tail, shown
