"""zone-tool check [DIR]: run the guard's scope-cached check and print its result."""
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
    """zone-tool check [DIR]: run the guard's scope-cached check and print its result. With no DIR, the lane's
    zone (CODETEAM_ZONE; . when it names none). Exits 0 clean or no type-check, 1 FAILS, 7 (COULD_NOT_RUN) when the check command
    exited 5 (it could not run).

    ZONE_CHECK_CMD gets DIR's paths (root forms mean CODETEAM_OWNS matches); `make check`
    gets DIR in its environment. For ZONE_CHECK_CMD, empty root owns passes no paths and
    unmatched owns skips the command. A ZONE_CHECK_TARGET (a rustup triple; make zone-check sets it from a
    command-line TARGET only) makes it `cargo check --manifest-path <DIR>/Cargo.toml --all-targets --target <triple>`
    through bin/cargo instead, its clean result kept apart per triple. A request folder is widened first (widen_once):
    a jj folder only when widen_needed says so (no widen record, or one that cannot be read; its own files, the
    manifest or the working-copy commit changed since the last widen; or its own files or commit id cannot be read);
    a folder with no .jj goes to jj_widen_request, whose rules decide.
    """
    root = top()
    # The request folder is widened here, before ZONE_CHECK_CMD runs; a jj folder whose widen record matches its own
    # files, the manifest and the working-copy commit is left as it is, and a folder with no .jj is left to
    # jj_widen_request's rules.
    widen_once(root, os.environ)
    g = _guards_load_strict(root)
    ok, tail, shown = run_check(root, args[0] if args and args[0] else _zone_dir(), code_hash(root, None, snapshot(root)), g,
                                os.environ.get("ZONE_CHECK_TARGET") or None)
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
