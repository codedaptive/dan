from pathlib import Path

from dan.paths.env_name import env_name
from dan.zone.ports import local_time
from dan.zone._check_scope import _check_scope
from dan.zone.check_command import check_command
from dan.zone.check_could_not_run import CHECK_COULD_NOT_RUN
from dan.zone.check_request import check_request
from dan.zone.checker_identity import checker_identity
from dan.zone.run_group import test_group
from dan.zone.run_slot_argv import run_slot_argv
from dan.zone.run_slot_fault import run_slot_fault

_NO_OWN_CHANGE = "zone-check: the request's own committed diff changes no file; nothing to check"


def _request_match(hit, wo, head, request):
    if request is not None and request["cctao"] is None:
        return False
    if wo is not None and (head is None or hit.get("head") != head):
        return False
    return hit.get("request") == request


def _cache_match(hit, tree_hash, shown, checker, wo, head, request):
    return (bool(hit) and hit.get("hash") == tree_hash and hit.get("cmd") == shown and hit.get("checker") == checker
            and hit.get("ok") and _request_match(hit, wo, head, request))


def _verdict(root, r, *, ports):
    """The check's verdict lines: the last non-empty line of stdout, then of stderr, then the check-output path.
    Each run overwrites codeteam-check-output.txt beside the guard file with stdout followed by stderr."""
    full = Path(ports.git.git_dir(str(root))) / "codeteam-check-output.txt"
    ports.files.write_atomic(full, r.text() + r.error_text())
    lines = [next((l for l in reversed(out.splitlines()) if l.strip()), None) for out in (r.text(), r.error_text())]
    return [l for l in lines if l is not None] + [f"zone-check: full output: {full}"]


def _execute(root, d, shared, cmd, shown, every_group, slotted, *, ports):
    if not cmd:
        return True, [_NO_OWN_CHANGE if shared == [] else
                      f"zone-check: DIR=. matches none of {env_name('CODETEAM_OWNS')}; nothing to check"]
    argv = run_slot_argv(cmd, ports=ports) if slotted else cmd
    print(f"zone-test: type-check first: {shown}", flush=True)
    env = dict(ports.env, DIR="." if shared is not None else d or ".")
    if not slotted:
        env[env_name("CODETEAM_SLOT_NO_FALLBACK")] = "1"
    if every_group:
        env.pop("GROUP", None)
    else:
        env.setdefault("GROUP", test_group(ports.env))
    r = ports.proc.run(argv, cwd=str(root), env=env, stdin=None)
    if fault := run_slot_fault(r.returncode, r.error_text()):
        return CHECK_COULD_NOT_RUN, [fault, "zone-check: the type check got no build slot "
                                            f"(codeteam-slot exited {r.returncode}); it did not run"]
    ok = CHECK_COULD_NOT_RUN if r.returncode == 5 else r.returncode == 0
    return ok, _verdict(root, r, ports=ports)


def _base(root, d, shared, *, ports):
    if shared is not None or ports.files.resolve(root / (d or ".")) == ports.files.resolve(root):
        return "."
    return d.rstrip("/")


def _row(tree_hash, ok, shown, checker, wo, head, request, *, ports):
    row = {"hash": tree_hash, "ok": ok, "time": local_time(ports.clock).isoformat(timespec="seconds"), "cmd": shown,
           "checker": checker}
    if wo is not None:
        row["head"] = head
    if request is not None:
        row["request"] = request
    return row


def run_check(root, d, tree_hash, g, target=None, all_groups=False, *, ports):
    wo, head, request, shared = check_request(root, target, ports=ports)
    base = _base(root, d, shared, ports=ports)
    command = check_command(root, d, base, target, wo, shared=shared, ports=ports)
    if command is None:
        return None, [], None
    cmd, shown, text = command
    every_group = all_groups and target is None
    scope = _check_scope(base, target, every_group, ports=ports)
    checker = checker_identity(root, text, ports=ports)
    checks = g.setdefault("checks", {})
    if _cache_match(checks.get(scope), tree_hash, shown, checker, wo, head, request):
        return True, [], shown
    ok, tail = _execute(root, d, shared, cmd, shown, every_group, target is None, ports=ports)
    if ok is CHECK_COULD_NOT_RUN:
        return ok, tail, shown
    g["checks"] = {s: c for s, c in checks.items() if c.get("hash") == tree_hash}
    g["checks"][scope] = _row(tree_hash, ok, shown, checker, wo, head, request, ports=ports)
    return ok, tail, shown
