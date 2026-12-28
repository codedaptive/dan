import json

from dan.paths.env_name import env_name
from dan.zone._key_parts import _key_parts
from dan.zone.code_hash import code_hash
from dan.zone.is_listing_run import is_listing_run
from dan.zone.read_record import read_record
from dan.zone.record_path import record_path
from dan.zone.record_skipped import record_skipped
from dan.zone.scope_dirs import scope_dirs
from dan.zone.snapshot import snapshot
from dan.zone.storage import is_dir, write_in_place
from dan.zone.whole_rerun_clears import whole_rerun_clears


def record_hit(root, key, salt, scope_arg, command=None, *, ports):
    landing = ports.env.get(env_name("CODETEAM_LANDING")) == "1"
    snap = snapshot(root, ports=ports)
    before = code_hash(root, None, snap, ports=ports)
    scope = scope_dirs(root, scope_arg, ports=ports) if scope_arg else None
    sbefore = code_hash(root, scope, snap, ports=ports) if scope else None
    if is_listing_run(ports.env):
        return None, snap, before, scope, sbefore
    rec = read_record(root, key, ports=ports)
    if rec and command is not None and rec.get("command", command) != command:
        rec = None
    if rec and rec.get("kinds") != ports.rules.kinds_mode(ports.env):
        rec = None
    if rec and record_skipped(rec) > 0:
        rec = None
    hit = rec and rec.get("result") in ("PASS", "FAIL") and rec.get("salt", "") == salt and (
        rec.get("hash") == before or (not landing and scope and rec.get("scope") == scope and rec.get("scope_hash") == sbefore))
    if not landing and not hit and rec and scope and rec.get("result") in ("PASS", "FAIL") and rec.get("salt", "") == salt:
        old_scope = rec.get("scope") or []
        wide = {e.split("!")[0] for e in scope}
        if old_scope and not any("!" in e for e in old_scope) and wide <= set(old_scope) \
                and rec.get("scope_hash") == code_hash(root, old_scope, snap, ports=ports):
            rec["scope"], rec["scope_hash"] = scope, sbefore
            write_in_place(record_path(root, key), json.dumps(rec, indent=1) + "\n", ports=ports)
            hit = True
    _, d, filters = _key_parts(key)
    if hit and rec.get("result") == "FAIL" and d is not None and \
            (filters or not is_dir(root / d, ports=ports) or whole_rerun_clears(root, key, d, rec, ports=ports) == []):
        hit = False
    return (rec if hit else None), snap, before, scope, sbefore
