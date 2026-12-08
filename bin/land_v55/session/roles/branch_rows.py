from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def branch_rows(t, lane_branch="Lane branches"):
    # SPEC v5.5 §2, §5 step 3, §7 step 1: no landing branch; each zone, orc included, has its zone/<zone> bookmark.
    if host.landing(t) and host.land_v55(t):
        return (f"| `{t.base}` | Proven code; moved only by the landing script's publish (G8). |\n"
                f"| `{t.integration}` | Where one approved squash at a time is landed and tested (G6-G7); only the "
                "landing script moves it. |\n"
                "| `zone/<zone>` | One per zone, orc included: the zone's work since "
                f"`{t.base}`; moved by `join` and `squash`, and onto the new `{t.base}` after each publish. |\n"
                f"| Request folder | One request: {host.history_words(t)['request_folder_kind']} cut from its zone's "
                "newest commit, joined with `join`. |")
    if host.lab_lands(t):
        # A lab lands on its base itself: codeteam-land's integration and landing are the base (Designer-Aimodel
        # #6794 via creator #4277, 2026-11-14: aimodel's seat text named three branches it does not have).
        return (f"| `{t.base}` | The lab's one branch: work lands on it directly, one work order at a time (Stage 4); "
                "a lab has no `integration` or `landing` branch. |\n"
                f"| Work order tree | One work order, cut from `{t.base}`, moved by its agent. |")
    if host.landing(t):
        return (f"| `{t.base}` | Proven code; moved only by Stage 7, by fast-forward. |\n"
                f"| `{t.integration}` | A copy of `{t.base}`, fast-forwarded to it right after it moves; "
                "every work order tree is cut from it. |\n"
                f"| `{host.landing_branch(t)}` | Work that has landed and is not yet proven; moved only by Stage 4. |\n"
                f"| Work order tree | One work order, cut from `{t.integration}`, moved by its agent. |")
    if t.lab:
        return (f"| `{t.base}` | Default branch; the shipping code. Lanes squash their work onto it. |\n"
                f"| {lane_branch} | One per lane, cut from `{t.base}` |\n"
                f"| `unit/<lane>/<feature>` | One per worker and feature, cut from its lane |")
    return (f"| `{t.base}` | Default branch; the shipping code |\n"
            f"| `{t.integration}` | Cut from `{t.base}`; where the house is put in order |\n"
            f"| `{t.exchange}` | Cut from `{t.integration}`; where lanes trade work; often red |\n"
            f"| {lane_branch} | One per lane, cut from `{t.exchange}` |\n"
            f"| `unit/<lane>/<feature>` | One per worker and feature, cut from its lane |")
