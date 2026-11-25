from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def load_fix_request(team: Team, name: str, C: str, when: str) -> bool:
    """At a test's third load failure (the caller has logged this one), ask its owning zone once to remove the test's
    dependence on time, and log the "fix request"; never a second request for the same test (SPEC v5.5 Stage 7 step 5,
    creator #7311). True when the request was sent."""
    rows = [row for row in host.load_log_rows(team) if row.get("test") == name]
    count = sum(row["kind"] == "load failure" for row in rows)
    if count < 3 or any(row["kind"] == "fix request" for row in rows):
        return False
    zone = host.validation_zone(team, name)
    team.notify(host.zone_coordinator(team, zone), "REQUEST",
                f"LOAD-FAILURE {name} | zone {zone} | its third load failure in validation (C {C[:10]}). Remove its "
                f"dependence on time: wait on the event, not a clock (rule 11: a test proves an outcome, never how "
                f"fast; SPEC v5.5 Stage 7 step 5, creator #7311). This is the only request for this test; later load "
                f"failures go to land/{host.LOAD_FAILURES_FILE} only.")
    host.append_load_log(team, {
        "time": when, "kind": "fix request", "rule": 4, "commit": C, "test": name, "zone": zone, "load_failures": count,
        "reason": "rule 4: a test's third load failure asks its zone once to remove its dependence on time "
                  "(SPEC v5.5 Stage 7 step 5, creator #7311)"})
    return True
