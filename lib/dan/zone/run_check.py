"""(ok, tail, shown) for DIR's check; reuse the latest clean result for the same tree, scope, command and checker."""
from pathlib import Path

from dan.zone.ports import local_time
from dan.zone._check_scope import _check_scope
from dan.zone.check_command import check_command
from dan.zone.check_could_not_run import CHECK_COULD_NOT_RUN
from dan.zone.checker_identity import checker_identity
from dan.zone.commit_state import commit_state
from dan.zone.run_group import test_group
from dan.zone.wuji_request_dir import wuji_request_dir


def _cache_match(hit, tree_hash, shown, checker, wo, head):
    if not hit:
        return False
    if wo is not None and hit.get("head") != head:
        return False
    return hit.get("hash") == tree_hash and hit.get("cmd") == shown and hit.get("checker") == checker and hit.get("ok")


def _clean_head(root, wo, *, ports):
    if wo is None:
        return None
    commit, clean = commit_state(root, ports=ports)
    return commit if clean else None


def _verdict(root, r, *, ports):
    """The check's verdict lines: the last non-empty line of stdout, then of stderr, then where its full output
    (stdout then stderr, overwritten on each run) is kept, beside the guard file in the worktree's git dir."""
    full = Path(ports.git.git_dir(str(root))) / "codeteam-check-output.txt"
    ports.files.write_atomic(full, r.text() + r.error_text())
    lines = [next((l for l in reversed(out.splitlines()) if l.strip()), None) for out in (r.text(), r.error_text())]
    return [l for l in lines if l is not None] + [f"zone-check: full output: {full}"]


def _execute(root, d, cmd, shown, every_group, *, ports):
    if not cmd:
        return True, ["zone-check: DIR=. matches none of CODETEAM_OWNS; nothing to check"]
    print(f"zone-test: type-check first: {shown}", flush=True)
    env = dict(ports.env, DIR=d or ".")
    if every_group:
        env.pop("GROUP", None)
    else:
        env.setdefault("GROUP", test_group(ports.env))
    r = ports.proc.run(cmd, cwd=str(root), env=env, stdin=None)
    ok = CHECK_COULD_NOT_RUN if r.returncode == 5 else r.returncode == 0
    return ok, _verdict(root, r, ports=ports)


def run_check(root, d, tree_hash, g, target=None, all_groups=False, *, ports):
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
    base = "." if ports.files.resolve(root / (d or ".")) == ports.files.resolve(root) else d.rstrip("/")
    wo = root.name if wuji_request_dir(root, ports=ports) is not None else None
    command = check_command(root, d, base, target, wo, ports=ports)
    if command is None:
        return None, [], None
    cmd, shown, text = command
    every_group = all_groups and target is None
    scope = _check_scope(base, target, every_group, ports=ports)
    checker = checker_identity(root, text, ports=ports)
    checks = g.setdefault("checks", {})
    head = _clean_head(root, wo, ports=ports)
    if _cache_match(checks.get(scope), tree_hash, shown, checker, wo, head):
        return True, [], shown
    ok, tail = _execute(root, d, cmd, shown, every_group, ports=ports)
    if ok is CHECK_COULD_NOT_RUN:
        return ok, tail, shown
    g["checks"] = {s: c for s, c in checks.items() if c.get("hash") == tree_hash}
    g["checks"][scope] = {"hash": tree_hash, "ok": ok, "time": local_time(ports.clock).isoformat(timespec="seconds"), "cmd": shown,
                         "checker": checker}
    if wo is not None:
        g["checks"][scope]["head"] = head
    return ok, tail, shown
