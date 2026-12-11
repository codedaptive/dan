"""zone-tool check [--all-groups] [DIR]: run the guard's scope-cached check and print its result."""
import os

from zone_tool._guards_load_strict import _guards_load_strict
from zone_tool._zone_dir import _zone_dir
from zone_tool.check_could_not_run import CHECK_COULD_NOT_RUN
from zone_tool.cmd_test_run import COULD_NOT_RUN
from zone_tool.code_hash import code_hash
from zone_tool.guards_write_back import guards_write_back
from zone_tool.run_check import run_check
from zone_tool.snapshot import snapshot
from zone_tool.top import top
from zone_tool.widen_once import widen_once


def cmd_check(args):
    """zone-tool check [--all-groups] [DIR]: run the guard's scope-cached check and print its result. With no DIR, the lane's
    zone (CODETEAM_ZONE; . when it names none). Exits 0 clean or no type-check, 1 FAILS, 7 (COULD_NOT_RUN) when the check command
    exited 5 (it could not run).

    ZONE_CHECK_CMD gets DIR's paths (root forms mean CODETEAM_OWNS matches); `make check`
    gets DIR in its environment. For ZONE_CHECK_CMD, empty root owns passes no paths and
    unmatched owns skips the command. A ZONE_CHECK_TARGET (a rustup triple; make zone-check sets it from a
    command-line TARGET only) makes it `cargo check --manifest-path <DIR>/Cargo.toml --all-targets --target <triple>`
    through bin/cargo instead, its clean result kept apart per triple. --all-groups (make zone-check passes it when
    neither GROUP nor TARGET is on its command line) runs a check with no target with GROUP unset, so `make check`
    compiles every group the package has a test folder for, its clean result kept apart under ` group=all` (one scope
    for every group when ZONE_CHECK_GROUP_BLIND=1 and ZONE_CHECK_CMD is set). Without
    --all-groups (land's direct check) GROUP is the caller's (GROUP or CODETEAM_TEST_GROUP in its environment), else
    the run's group; only --all-groups turns the all-groups check on.
    The folder is first handed to widen_once, which passes it to jj_widen_request(root, environ); that shared seam's
    own rules decide whether it is widened.
    """
    root = top()
    # The folder goes to jj_widen_request (through widen_once) before ZONE_CHECK_CMD runs, so the check reads
    # the widened tree; jj_widen_request's own rules decide whether anything changes.
    widen_once(root, os.environ)
    g = _guards_load_strict(root)
    rest = [a for a in args if a != "--all-groups"]
    ok, tail, shown = run_check(root, rest[0] if rest and rest[0] else _zone_dir(), code_hash(root, None, snapshot(root)), g,
                                os.environ.get("ZONE_CHECK_TARGET") or None, all_groups="--all-groups" in args)
    guards_write_back(root, g)
    if ok is None:
        print("zone-check: this team has no type-check (no `make check` and no ZONE_CHECK_CMD)")
        return 0
    for l in tail:
        print(l)
    if ok is CHECK_COULD_NOT_RUN:
        print(f"zone-check: could not run ({shown})")
        return COULD_NOT_RUN
    print(f"zone-check: {'clean' if ok else 'FAILS'} ({shown})")
    return 0 if ok else 1
