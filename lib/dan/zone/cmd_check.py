"""zone-tool check [--all-groups] [DIR]: run the guard's scope-cached check and print its result."""
import sys
from pathlib import Path

from dan.zone._guards_load_strict import _guards_load_strict
from dan.zone._zone_dir import _zone_dir
from dan.zone.check_could_not_run import CHECK_COULD_NOT_RUN
from dan.zone.code_hash import code_hash
from dan.zone.constants import COULD_NOT_RUN
from dan.zone.guards_write_back import guards_write_back
from dan.zone.run_check import run_check
from dan.zone.run_slot_missing import RunSlotMissing
from dan.zone.snapshot import snapshot
from dan.zone.widen_request import widen_request


def cmd_check(args, *, ports):
    """zone-tool check [--all-groups] [DIR]: run the guard's scope-cached check and print its result. With no DIR, the lane's
    zone (CCDAN_ZONE; . when it names none). Exits 0 clean or no type-check, 1 FAILS, 2 when codeteam-slot is not
    found (nothing ran), 7 (COULD_NOT_RUN) when the check command exited 5 (it could not run) or got no build slot
    (codeteam-slot's fault line is printed).
    The ZONE_CHECK_CMD and `make check` checks run under `codeteam-slot --always` unless a held ticket verifies.

    ZONE_CHECK_CMD gets DIR's paths (root forms mean CCDAN_OWNS matches); `make check`
    gets DIR in its environment. For ZONE_CHECK_CMD, empty root owns passes no paths and
    unmatched owns skips the command. A ZONE_CHECK_TARGET (a rustup triple; make zone-check sets it from a
    command-line TARGET only) makes it `cargo check --manifest-path <DIR>/Cargo.toml --all-targets --target <triple>`
    through bin/cargo instead, its clean result kept apart per triple. --all-groups (make zone-check passes it when
    neither GROUP nor TARGET is on its command line) runs a check with no target with GROUP unset, so `make check`
    compiles every group the package has a test folder for, its clean result kept apart under ` group=all` (one scope
    for every group when ZONE_CHECK_GROUP_BLIND=1 and ZONE_CHECK_CMD is set). Without
    --all-groups (land's direct check) GROUP is the caller's (GROUP or CCDAN_TEST_GROUP in its environment), else
    the run's group; only --all-groups turns the all-groups check on.
    The folder is first handed to widen_request(root, environ); that shared seam's
    own rules decide whether it is widened.
    """
    root = Path(ports.git.root(str(ports.cwd)))
    widen_request(root, ports.env, ports=ports)
    g = _guards_load_strict(root, ports=ports)
    rest = [a for a in args if a != "--all-groups"]
    try:
        ok, tail, shown = run_check(root, rest[0] if rest and rest[0] else _zone_dir(ports=ports),
                                    code_hash(root, None, snapshot(root, ports=ports), ports=ports), g,
                                    ports.env.get("ZONE_CHECK_TARGET") or None, all_groups="--all-groups" in args,
                                    ports=ports)
    except RunSlotMissing as e:
        print(e, file=sys.stderr)
        return 2
    guards_write_back(root, g, ports=ports)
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
