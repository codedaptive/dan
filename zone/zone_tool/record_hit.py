"""The record that answers a --cached or --single run, or None, with the hashes it was judged by."""
import json
import os

from codeteam_kinds_mode import kinds_mode

from zone_tool._key_parts import _key_parts
from zone_tool.code_hash import code_hash
from zone_tool.read_record import read_record
from zone_tool.record_path import record_path
from zone_tool.scope_dirs import scope_dirs
from zone_tool.snapshot import snapshot
from zone_tool.whole_rerun_clears import whole_rerun_clears


def record_hit(root, key, salt, scope_arg, command=None):
    """The record that answers a --cached or --single run, or None, with the hashes it was judged by (the run
    stamps them into its own record): (hit, snap, before, scope, sbefore). A record answers when it is a finished
    PASS or FAIL with this salt and either the same whole tree or, with a scope, the same scope and nothing in it
    changed. Given the run's command (its words joined by spaces, as the record stores it), a record of another
    command never answers: a run corrected by its command alone runs (Orc-Codeteam-jj #4069, D386: a FAIL from a
    wrong invocation answered the corrected one, so it could not be corrected without a code change).
    A record answers, in either way, only a run of its own kinds mode: one with "kinds": "by-name" a run with
    CODETEAM_KINDS_BY_NAME=1, one without "kinds" a run without it (kinds_mode), since the two select different
    tests under the same command.
    A FAIL of a DIR never answers a narrow run (a filter, or DIR not a folder) nor a whole run the guard lets through
    (whole_rerun_clears is []: unlocked, or the FAIL names no existing path under DIR): a rerun of the same failing
    tests at the same tree must run, else a flake's FAIL never clears."""
    snap = snapshot(root)
    before = code_hash(root, None, snap)
    scope = scope_dirs(root, scope_arg) if scope_arg else None
    sbefore = code_hash(root, scope, snap) if scope else None
    rec = read_record(root, key)
    if rec and command is not None and rec.get("command", command) != command:
        rec = None
    if rec and rec.get("kinds") != kinds_mode(os.environ):
        rec = None
    hit = rec and rec.get("result") in ("PASS", "FAIL") and rec.get("salt", "") == salt and (
        rec.get("hash") == before or (scope and rec.get("scope") == scope and rec.get("scope_hash") == sbefore))
    # A record made before ports were split (2026-11-04) has the same scope without the "!rust" exclusions. It still
    # answers when nothing in that wider scope changed, and is restamped with the new scope (else every record on the
    # machine would miss once and every lane rerun its whole set, which happened within the hour).
    if not hit and rec and scope and rec.get("result") in ("PASS", "FAIL") and rec.get("salt", "") == salt:
        old_scope = rec.get("scope") or []
        wide = {e.split("!")[0] for e in scope}
        # the record's own (older, wider) scope covers the new one, and nothing in it changed
        if old_scope and not any("!" in e for e in old_scope) and wide <= set(old_scope) \
                and rec.get("scope_hash") == code_hash(root, old_scope, snap):
            rec["scope"], rec["scope_hash"] = scope, sbefore
            record_path(root, key).write_text(json.dumps(rec, indent=1) + "\n")
            hit = True
    _, d, filters = _key_parts(key)
    if hit and rec.get("result") == "FAIL" and d is not None and \
            (filters or not (root / d).is_dir() or whole_rerun_clears(root, key, d, rec) == []):
        hit = False
    return (rec if hit else None), snap, before, scope, sbefore
