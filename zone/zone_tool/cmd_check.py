"""zone-tool check [DIR]: run the guard's scope-cached check and print its result."""
import os

from codeteam_jj_widen_request import jj_widen_request
from zone_tool._guards_load_strict import _guards_load_strict
from zone_tool._zone_dir import _zone_dir
from zone_tool.code_hash import code_hash
from zone_tool.guards_write_back import guards_write_back
from zone_tool.run_check import run_check
from zone_tool.snapshot import snapshot
from zone_tool.top import top


def cmd_check(args):
    """zone-tool check [DIR]: run the guard's scope-cached check and print its result. With no DIR, the lane's
    zone (CODETEAM_ZONE; . when it names none).

    ZONE_CHECK_CMD gets DIR's paths (root forms mean CODETEAM_OWNS matches); `make check`
    gets DIR in its environment. For ZONE_CHECK_CMD, empty root owns passes no paths and
    unmatched owns skips the command. A ZONE_CHECK_TARGET (a rustup triple; make zone-check sets it from a
    command-line TARGET only) makes it `cargo check --manifest-path <DIR>/Cargo.toml --all-targets --target <triple>`
    through bin/cargo instead, its clean result kept apart per triple. A jj request folder is widened first
    (jj_widen_request).
    """
    root = top()
    # A v5.5 request folder cut under an older manifest gains new root_files and deps entries here
    # (codeteam-land folder-widen), before ZONE_CHECK_CMD runs.
    jj_widen_request(root, os.environ)
    g = _guards_load_strict(root)
    ok, tail, shown = run_check(root, args[0] if args and args[0] else _zone_dir(), code_hash(root, None, snapshot(root)), g,
                                os.environ.get("ZONE_CHECK_TARGET") or None)
    guards_write_back(root, g)
    if ok is None:
        print("zone-check: this team has no type-check (no `make check` and no ZONE_CHECK_CMD)")
        return 0
    for l in tail:
        print(l)
    print(f"zone-check: {'clean' if ok else 'FAILS'} ({shown})")
    return 0 if ok else 1
