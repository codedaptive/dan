# codechi:test zit
"""Restart targets for v5.5 split paths and shared lane modules."""
import pytest
from dan.landing.validation.restarts import restart_targets
from dan.testing.validation import validation_inputs


@pytest.mark.parametrize("path, expected", [
    pytest.param("bin/land_v55/cmd_join.py", {"loops": False, "runners": True, "buildq": False}, id="function"),
    pytest.param("bin/land_v55/__init__.py", {"loops": False, "runners": True, "buildq": False}, id="package-init"),
    pytest.param("bin/land_v55/session/session_env.py", {"loops": True, "runners": True, "buildq": False}, id="session"),
    pytest.param("bin/land_v55x/a.py", {"loops": False, "runners": False, "buildq": False}, id="similar-folder"),
    pytest.param("bin/buildq/runner/runner.py", {"loops": False, "runners": False, "buildq": True}, id="buildq-package"),
    pytest.param("bin/buildqx/a.py", {"loops": False, "runners": False, "buildq": False}, id="buildq-similar-folder"),
    pytest.param("share/codeteam_jj_fix_diff.py", {"loops": False, "runners": True, "buildq": False}, id="jj-piece"),
    pytest.param("share/codeteam_jjx.py", {"loops": False, "runners": False, "buildq": False}, id="jj-similar-name"),
    pytest.param("share/lane_walls.py", {"loops": False, "runners": True, "buildq": False}, id="lane-walls"),
    pytest.param("share/lane_walls_walls.py", {"loops": False, "runners": True, "buildq": False}, id="lane-walls-piece"),
    pytest.param("lib/dan/paths/patterns.py", {"loops": True, "runners": True, "buildq": True}, id="lane-path-matches"),
    pytest.param("share/lane_count_lines.py", {"loops": False, "runners": True, "buildq": False}, id="lane-prefix"),
    pytest.param("share/codeteam_launchd_plist.py", {"loops": True, "runners": False, "buildq": False},
                 id="launchd-piece"),
    pytest.param("share/codeteam_launchdx.py", {"loops": False, "runners": False, "buildq": False},
                 id="launchd-similar-name"),
])
def test_restart_targets_v55_paths(path, expected):
    assert restart_targets(validation_inputs(program_modules=lambda *_: set()), [path]) == expected


@pytest.mark.parametrize("row_id,paths,expected", [
        ("dan", ["lib/dan/model/state.py"], {"loops": True, "runners": True, "buildq": True}),
        ("dan_conditions", ["lib/dan/model/CONDITIONS.md"], {"loops": False, "runners": False, "buildq": False}),
        ("dan_testing", ["lib/dan/testing/__init__.py"], {"loops": False, "runners": False, "buildq": False}),
        ("dan_layers", ["lib/dan/layers.py"], {"loops": False, "runners": False, "buildq": False}),
        ("dan_layers_helper", ["lib/dan/layers_imports.py"], {"loops": False, "runners": False, "buildq": False}),
        ("dan_neighbor", ["lib/danger/other.py"], {"loops": False, "runners": False, "buildq": False}),
        ("codeteam2", ["v2/codeteam2/x.py"], {"loops": True, "runners": False, "buildq": False}),
        ("v2_bin", ["v2/bin/codeteam2"], {"loops": True, "runners": False, "buildq": False}),
        ("v1_cli", ["bin/codeteam"], {"loops": True, "runners": False, "buildq": False}),
        ("detached_wo_branches", ["share/codeteam_detached_wo_branches.py"], {"loops": True, "runners": False, "buildq": False}),
        ("v2_tests", ["v2/tests/x.py"], {"loops": False, "runners": False, "buildq": False}),
        ("decisions", ["v2/DECISIONS.md"], {"loops": False, "runners": False, "buildq": False}),
        ("retired_jj", ["share/codeteam_jj.py"], {"loops": False, "runners": True, "buildq": False}),
        ("retired_commit_of", ["share/codeteam_commit_of.py"], {"loops": False, "runners": True, "buildq": False}),
        ("retired_stale_index_lock", ["share/codeteam_stale_index_lock.py"], {"loops": False, "runners": True, "buildq": False}),
        ("landing_program", ["bin/codeteam-land"], {"loops": False, "runners": True, "buildq": False}),
        ("ran_parser", ["lib/dan/timefmt/ran.py"], {"loops": True, "runners": True, "buildq": True}),
        ("build_queue", ["bin/codeteam-buildq"], {"loops": False, "runners": False, "buildq": True}),
        ("hang_helper", ["share/codeteam_hang.py"], {"loops": False, "runners": False, "buildq": True}),
        ("buildq_share_module", ["share/codeteam_job_port.py"], {"loops": False, "runners": False, "buildq": True}),
        ("launchd_module", ["share/codeteam_launchd.py"], {"loops": True, "runners": True, "buildq": False}),
        ("runner_jobs", ["share/codeteam_runner_jobs.py"], {"loops": True, "runners": True, "buildq": False}),
        ("docs", ["docs/readme.md"], {"loops": False, "runners": False, "buildq": False}),
        ("combined", ["v2/bin/codeteam2", "bin/codeteam-land", "share/codeteam_hang.py"],
         {"loops": True, "runners": True, "buildq": True}),
], ids=lambda value: value if isinstance(value, str) else None)
def test_restart_targets(row_id, paths, expected):
    ports = validation_inputs(program_modules=lambda root, entry: {entry})
    assert restart_targets(ports, paths) == expected
