# codechi:test zit
"""Only the time spent running tests counts toward follow-up, which belongs to the changed zone."""
from types import SimpleNamespace

from dan.landing.queue.followups import followup_zone, slow_followup_request, step_owner
from dan.landing.queue.timing import is_test_step, slow_tests_flag, step_run_seconds
from dan.testing.landing_queue import queue_ports


def flag():
    return {"total_s": 960.0, "limit_s": 900, "steps": [
        {"step": "tests cli (bin)", "run_s": 600.0, "queued_s": 200.0},
        {"step": "unit tests (tests/unit)", "run_s": 360.0, "queued_s": 0.0}]}


def rows():
    return [{"step": "tests cli (bin)", "result": "pass", "seconds": 800.0, "queued": 200},
            {"step": "unit tests (tests/unit)", "result": "pass", "seconds": 360.0}]


def test_step_run_seconds():
    cases = [
        ("no_queue", {"seconds": 10.0}, 10.0),
        ("null_queue", {"seconds": 10.0, "queued": None}, 10.0),
        ("queued", {"seconds": 10.0, "queued": 3.0}, 7.0),
        ("queued_exceeds_seconds", {"seconds": 10.0, "queued": 11.0}, 0.0),
        ("prefers_ran", {"seconds": 202.0, "queued": 22, "ran": 7}, 7),
        ("zero_ran", {"seconds": 202.0, "queued": 22, "ran": 0}, 0),
    ]
    for row_id, row, expected in cases:
        assert step_run_seconds(row) == expected, row_id


def test_slow_tests_flag():
    cases = [
        ("ran_reported_over_limit", [{"step": "tests server (crates/server)", "seconds": 1300.0, "queued": 100, "ran": 901}],
         {"total_s": 901, "limit_s": 900, "steps": [
             {"step": "tests server (crates/server)", "run_s": 901, "queued_s": 100}]}),
        # Orc-Codeteam-jj #4501 (D521): a calling zone's RIT step ("rits <zone> (...)", D491) is a test step, so its
        # run counts toward R-26's limit and its build-queue wait does not.
        ("rit_run_not_queue", [{"step": "rits VaultKit (packages/kits/VaultKit)", "seconds": 1250.0, "queued": 300},
                               {"step": "type check", "seconds": 4000}],
         {"total_s": 950.0, "limit_s": 900,
          "steps": [{"step": "rits VaultKit (packages/kits/VaultKit)", "run_s": 950.0, "queued_s": 300}]}),
        ("at_limit", [{"step": "tests cli (bin)", "seconds": 900.0}], None),
        ("queue_excluded", [{"step": "tests cli (bin)", "seconds": 1000.0, "queued": 200}], None),
        ("not_a_test_step", [{"step": "type check", "seconds": 2000}], None),
        ("name_key_over_limit", [{"name": "tests cli (bin)", "seconds": 900.1}],
         {"total_s": 900.1, "limit_s": 900, "steps": [{"step": "tests cli (bin)", "run_s": 900.1, "queued_s": 0.0}]}),
        ("orders_and_records_all_test_steps", [rows()[1], {"step": "repo gates", "seconds": 5000}, rows()[0]], flag()),
        ("ties_keep_input_order", [{"step": "tests forge (forge)", "seconds": 500.0},
                                   {"step": "tests cli (bin)", "seconds": 500.0}],
         {"total_s": 1000.0, "limit_s": 900, "steps": [
             {"step": "tests forge (forge)", "run_s": 500.0, "queued_s": 0.0},
             {"step": "tests cli (bin)", "run_s": 500.0, "queued_s": 0.0}]}),
        ("parallel_steps_count_once", [{"step": "tests cli (bin)", "seconds": 600, "queued": 0, "end": 700},
                                       {"name": "tests forge (forge)", "seconds": 600, "queued": 0, "end": 700}], None),
        ("serial_steps_add_and_keep_details", [{"step": "tests cli (bin)", "seconds": 600, "queued": 0, "end": 600},
                                               {"name": "tests forge (forge)", "seconds": 600, "queued": 0, "end": 1200}],
         {"total_s": 1200, "limit_s": 900, "steps": [
             {"step": "tests cli (bin)", "run_s": 600, "queued_s": 0},
             {"step": "tests forge (forge)", "run_s": 600, "queued_s": 0}]}),
    ]
    for row_id, steps, expected in cases:
        assert slow_tests_flag(steps) == expected, row_id


def test_followup_zone():
    # Q-slow-owner (b): the changed work order's zone owns the follow-up when the slow zone holds no changed file.
    cases = [
        ("slow_zone_changed", "tests forge (forge)", "cli", ["bin/x", "forge/y"], "forge"),
        ("own_zone", "tests cli (bin)", "cli", [], "cli"),
        ("slow_zone_unchanged", "tests forge (forge)", "cli", ["bin/x"], "cli"),
        ("rit_zone_unchanged", "rits forge (forge)", "cli", [], "cli"),
        ("orc_changed", "unit tests (tests/unit)", "cli", ["tests/unit/t.py"], "orc"),
        ("orc_unchanged", "unit tests (tests/unit)", "cli", ["bin/x"], "cli"),
        ("no_work_order_zone", "tests forge (forge)", None, ["bin/x"], "forge"),
    ]
    team = SimpleNamespace(zones={"cli": ["bin"], "forge": ["forge"]}, manifest="team.toml")
    for row_id, step, zone, files, expected in cases:
        assert followup_zone(team, step, zone, files, ports=queue_ports()) == expected, row_id


def test_slow_followup_request():
    entry = {"id": "slow#3", "zone": "cli", "from": {"wo": "w1", "stage": 2, "commit": "abcdefghijk"},
             "total_s": 960.0, "steps": [{"step": "tests forge (forge)", "run_s": 960.0, "queued_s": 0.0}]}
    why = ("Its slowest tests are zone forge's, which holds no file this landing changed, so the follow-up is this "
           "work order's zone's: find what in its change made the landing reach that far.")
    cases = [("work_order_zone", entry, why, True),
             ("slowest_zone", entry | {"zone": "forge"}, "holds no file", False)]
    team = SimpleNamespace(zones={"cli": ["bin"], "forge": ["forge"]}, manifest="team.toml")
    for row_id, case, text, present in cases:
        assert (text in slow_followup_request(team, case, ports=queue_ports())) is present, row_id


def test_is_test_step():
    for name in ("tests cli (bin)", "tests forge (its lane's test)", "unit tests (tests/unit)",
                 "integration tests (tests/integration)", "rits moot (packages/kits/VaultKit)",
                 "rits forge (its lane's test)"):
        assert is_test_step(name), name
    for name in ("type check", "repo gates", "compile cli (bin)", "committed lock files current"):
        assert not is_test_step(name), name


def test_owner_falls_back_to_orchestrator_for_unowned_folders():
    team = SimpleNamespace(zones={"cli": ["bin"]})
    for step, owner in [("tests cli (bin)", "cli"), ("unit tests (bin)", "cli"),
                        ("unit tests (tests/unit)", "orc"), ("rits forge (its lane's test)", "forge")]:
        assert step_owner(team, step, ports=queue_ports()) == owner
