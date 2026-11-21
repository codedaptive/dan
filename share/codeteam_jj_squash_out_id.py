"""_squash_out: the change ID of a zone's squash still out, or "", read without a lock, for codeteam_jj._squash_out
(named squash_out_id because codeteam_jj_squash_out.py holds the public squash_out)."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _squash_out(state, zone_folder, origin, config, run):
    # One squash out per zone at a time (settled S-2): the last one is out while it exists and origin lacks it,
    # whether it sits on origin or behind it. A divergent one is out too: this only reads, so one divergent zone
    # does not stop a caller acting on the others; rework and withdraw refuse it.
    previous = host._recorded(state)
    if not previous:
        return ""
    try:
        place, _ = host._divergent._read_place(zone_folder, previous, origin, config, run)
    except host.Divergent:
        return previous
    return previous if place in ("current", "behind") else ""
