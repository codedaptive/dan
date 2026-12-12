"""(ok, tail, shown) for DIR's check; reuse the latest clean result for the same tree, scope, command and checker."""
import os
import subprocess

from zone_tool._check_scope import _check_scope
from zone_tool.check_command import check_command
from zone_tool.checker_identity import checker_identity
from zone_tool.check_could_not_run import CHECK_COULD_NOT_RUN
from zone_tool.commit_state import commit_state
from zone_tool.git_dir import git_dir
from zone_tool.now import now
from zone_tool.run_group import test_group
from zone_tool.wuji_request_dir import wuji_request_dir


def _cache_match(hit, tree_hash, shown, checker, wo, head):
    if not hit:
        return False
    if wo is not None and hit.get("head") != head:
        return False
    return hit.get("hash") == tree_hash and hit.get("cmd") == shown and hit.get("checker") == checker and hit.get("ok")


def _clean_head(root, wo):
    if wo is None:
        return None
    commit, clean = commit_state(root)
    return commit if clean else None


def _verdict(root, r):
    """The check's verdict lines: the last non-empty line of stdout, then of stderr, then where its full output
    (stdout then stderr, overwritten on each run) is kept, beside the guard file in the worktree's git dir."""
    full = git_dir(root) / "codeteam-check-output.txt"
    full.write_text(r.stdout + r.stderr)
    lines = [next((l for l in reversed(out.splitlines()) if l.strip()), None) for out in (r.stdout, r.stderr)]
    return [l for l in lines if l is not None] + [f"zone-check: full output: {full}"]


def _execute(root, d, cmd, shown, every_group):
    if not cmd:
        return True, ["zone-check: DIR=. matches none of CODETEAM_OWNS; nothing to check"]
    print(f"zone-test: type-check first: {shown}", flush=True)
    env = dict(os.environ, DIR=d or ".")
    if every_group:
        env.pop("GROUP", None)
    else:
        env.setdefault("GROUP", test_group())
    r = subprocess.run(cmd, cwd=root, capture_output=True, text=True, env=env)
    ok = CHECK_COULD_NOT_RUN if r.returncode == 5 else r.returncode == 0
    return ok, _verdict(root, r)


def run_check(root, d, tree_hash, g, target=None, all_groups=False):
    """(ok, tail, shown) for DIR's check; reuse the latest clean result for the same tree, scope, command and
    checker (checker_identity: the text and every file its words name, by path, contents and committed repo tree,
    except output-redirect targets).

    ZONE_CHECK_CMD receives DIR's paths as arguments; unmatched root owns is clean without
    running it. The command's environment carries DIR, and GROUP: the caller's, else this run's group. all_groups
    with no target runs the command with no GROUP, so `make check` compiles every group the package has a test folder
    for; its scope gains ` group=all`, and a non-unit run's ` group=<group>`, except that ZONE_CHECK_GROUP_BLIND=1
    with ZONE_CHECK_CMD set and no target keeps one scope.
    A target (a rustup triple) replaces ZONE_CHECK_CMD and `make check` with `cargo check --manifest-path
    <DIR>/Cargo.toml --all-targets --target <target>` through bin/cargo (the build queue), with no CODETEAM_OWNS
    expansion; its scope gains ` target=<target>`. ZONE_CHECK=0 still means no gate. ok None means no gate.
    A command that exits 5 could not run: ok is CHECK_COULD_NOT_RUN (falsy, not False) and no result is saved.
    When the command runs, tail is its verdict: the last non-empty line of its stdout, then of its stderr, then the
    path of its full output (codeteam-check-output.txt in the worktree's git dir, rewritten on each run of the command).
    """
    base = "." if (root / (d or ".")).resolve() == root.resolve() else d.rstrip("/")
    wo = root.name if wuji_request_dir(root) is not None else None
    command = check_command(root, d, base, target, wo)
    if command is None:
        return None, [], None
    cmd, shown, text = command
    every_group = all_groups and target is None
    scope = _check_scope(base, target, every_group)
    checker = checker_identity(root, text)
    checks = g.setdefault("checks", {})
    head = _clean_head(root, wo)
    if _cache_match(checks.get(scope), tree_hash, shown, checker, wo, head):
        return True, [], shown
    ok, tail = _execute(root, d, cmd, shown, every_group)
    if ok is CHECK_COULD_NOT_RUN:
        return ok, tail, shown
    g["checks"] = {s: c for s, c in checks.items() if c.get("hash") == tree_hash}
    g["checks"][scope] = {"hash": tree_hash, "ok": ok, "time": now().isoformat(timespec="seconds"), "cmd": shown,
                         "checker": checker}
    if wo is not None:
        g["checks"][scope]["head"] = head
    return ok, tail, shown
