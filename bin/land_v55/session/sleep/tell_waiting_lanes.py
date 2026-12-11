from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def tell_waiting_lanes(t, team, feature, by):
    for lane in team["lanes"]:
        p = host.await_file(t, lane)
        if not p.exists():
            continue
        have = set(p.read_text().split())
        if feature in have:
            host.post(t, t.lane_channel(lane), by, "NOTE", host.coord_name(lane),
                 f"feature {feature} is on {t.target}: run pull-down")
            have.discard(feature)
            p.write_text("".join(f"{x}\n" for x in sorted(have)))
