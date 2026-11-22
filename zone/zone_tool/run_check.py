"""(ok, tail, shown) for DIR's check; reuse the latest clean result for the same tree, scope and command."""
import os
import subprocess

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
    """(argv, shown) for ZONE_CHECK_CMD with DIR's paths as shell positional arguments, else
    the product's `make check` with no arguments. Empty argv skips unmatched owns; None means
    no gate, including when ZONE_CHECK=0.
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
            return [], shown
        return ["sh", "-c", os.environ["ZONE_CHECK_CMD"] + ' "$@"', "zone-check", *(paths or [])], shown
    r = subprocess.run(["make", "-n", "--no-print-directory", "check"], cwd=root, capture_output=True, text=True)
    if r.returncode == 0 or "No rule to make target" not in r.stderr:
        return ["make", "--no-print-directory", "check"], "make --no-print-directory check"
    return None


def run_check(root, d, tree_hash, g):
    """(ok, tail, shown) for DIR's check; reuse the latest clean result for the same tree, scope and command.

    ZONE_CHECK_CMD receives DIR's paths as arguments; unmatched root owns is clean without
    running it. The command's environment carries DIR, and GROUP: the caller's, else this run's group.
    ok None means no gate.
    """
    command = _check_command(root, d)
    if command is None:
        return None, [], None
    cmd, shown = command
    scope = "." if (root / (d or ".")).resolve() == root.resolve() else d.rstrip("/")
    if scope == ".":
        scope += " owns=" + os.environ.get("CODETEAM_OWNS", "")
    # The check runs with the caller's GROUP, else this run's group; a GROUP can declare more targets (moot's
    # Package.swift declares its integration and validation test targets only for their GROUP): a clean check of one
    # group never answers for another (Orc-Moot #3982).
    if test_group() != "unit":
        scope += " group=" + test_group()
    # One result per scope for this tree (D354): a lane that moves between DIRs, or between a DIR and its zone, does
    # not re-run a check command it already passed on the same code. Results for other trees are dropped when one is
    # saved.
    checks = g.setdefault("checks", {})
    hit = checks.get(scope) or {}
    if hit.get("hash") == tree_hash and hit.get("cmd") == shown and hit.get("ok"):
        return True, [], shown
    if cmd:
        print(f"zone-test: type-check first: {shown}", flush=True)
        # The check builds only the group this run proves (D617): with GROUP unset, moot's make check built every
        # test group (unit, integration, validation) before a unit run, three Xcode builds where one was needed.
        env = dict(os.environ, DIR=d or ".")
        env.setdefault("GROUP", test_group())
        r = subprocess.run(cmd, cwd=root, capture_output=True, text=True, env=env)
        ok = r.returncode == 0
        tail = (r.stdout + r.stderr).strip().splitlines()[-40:]
    else:
        ok, tail = True, ["zone-check: DIR=. matches none of CODETEAM_OWNS; nothing to check"]
    g["checks"] = {s: c for s, c in checks.items() if c.get("hash") == tree_hash}
    g["checks"][scope] = {"hash": tree_hash, "ok": ok, "time": now().isoformat(timespec="seconds"), "cmd": shown}
    return ok, tail, shown
