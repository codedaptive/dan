from dan.paths.env_name import env_name
from dan.zone.code_hash import code_hash


def record_current(root, rec, snap, whole, *, ports):
    if rec.get("hash") == whole:
        return True
    return ports.env.get(env_name("CODETEAM_LANDING")) != "1" and bool(rec.get("scope")) \
        and rec.get("scope_hash") == code_hash(root, rec["scope"], snap, ports=ports)
