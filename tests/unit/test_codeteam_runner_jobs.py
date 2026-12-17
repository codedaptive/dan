# codechi:test zit
"""dan.buildq.settlement.runner_jobs alone (D544): the runner jobs whose launchd program is one checkout's
bin/codeteam-land, wherever their manifests live. after_promote with it: tests/unit/land-v52-restart.py.
"""
import plistlib

import pytest

from dan.model import jobs as module
from dan.buildq.settlement import runner_jobs


@pytest.mark.parametrize("attribute, expected", [
    ("PREFIX", "com.codeteam"),
    ("OLD_PREFIX", "com.bob"),
    ("LABELS", ("com.codeteam.codeteam-land", "com.codeteam.codeteam-recheck", "com.codeteam.codeteam-validate",
                "com.bob.codeteam-land", "com.bob.codeteam-recheck", "com.bob.codeteam-validate")),
])
def test_launchd_label_constants(attribute, expected):
    assert getattr(module, attribute) == expected


def job(shared_files, agents, label, program, manifest, command):
    shared_files.ensure_folder(agents)
    args = ["/opt/homebrew/opt/python@3.15/bin/python3.15", str(program), str(manifest), command]
    shared_files.write(agents / f"{label}.plist", plistlib.dumps({"Label": label, "ProgramArguments": args}))


def test_a_fork_promote_finds_the_runners_of_its_program_and_not_production_s(tmp_path, shared_files):
    fork, production, agents = tmp_path / "fork", tmp_path / "production", tmp_path / "LaunchAgents"
    job(shared_files, agents, "com.bob.codeteam-land.mortar", fork / "bin/codeteam-land", fork / "teams/mortar.toml", "queue-run")
    job(shared_files, agents, "com.bob.codeteam-validate.mortar", fork / "bin/codeteam-land", fork / "teams/mortar.toml",
        "validate-run")
    job(shared_files, agents, "com.bob.codeteam-land.codeteam-jj", production / "bin/codeteam-land", fork / "teams/codeteam-jj.toml",
        "queue-run")
    job(shared_files, agents, "com.bob.codeteam-recheck.moot", production / "bin/codeteam-land", production / "teams/moot.toml",
        "recheck-run")
    assert runner_jobs(fork, agents, files=shared_files) == [(fork / "teams/mortar.toml", "queue-run"),
                                                (fork / "teams/mortar.toml", "validate-run")]
    assert runner_jobs(production, agents, files=shared_files) == [(fork / "teams/codeteam-jj.toml", "queue-run"),
                                                      (production / "teams/moot.toml", "recheck-run")]


def test_the_program_matches_through_a_symlinked_checkout(tmp_path, shared_files):
    real, agents = tmp_path / "real", tmp_path / "LaunchAgents"
    shared_files.ensure_folder(real)
    alias = tmp_path / "alias"
    shared_files.symlink(alias, real)
    job(shared_files, agents, "com.bob.codeteam-recheck.a", alias / "bin/codeteam-land", tmp_path / "a.toml", "recheck-run")
    assert runner_jobs(real, agents, files=shared_files) == [(tmp_path / "a.toml", "recheck-run")]


def test_a_home_manifest_is_read_from_home(tmp_path, shared_files):
    repo, agents = tmp_path / "repo", tmp_path / "LaunchAgents"
    job(shared_files, agents, "com.codeteam.codeteam-land.a", repo / "bin/codeteam-land", "~/teams/a.toml", "queue-run")
    assert runner_jobs(repo, agents, files=shared_files) == [(tmp_path / "teams/a.toml", "queue-run")]

def test_other_jobs_and_unreadable_files_are_not_runners(tmp_path, shared_files):
    repo, agents = tmp_path / "repo", tmp_path / "LaunchAgents"
    job(shared_files, agents, "com.bob.codeteam-buildq", repo / "bin/codeteam-buildq", tmp_path / "x.toml", "run")
    shared_files.write(agents / "com.bob.codeteam-land.short.plist",
        plistlib.dumps({"ProgramArguments": ["python3", str(repo / "bin/codeteam-land")]}))
    shared_files.write(agents / "com.bob.codeteam-land.broken.plist", "not a plist")
    assert runner_jobs(repo, agents, files=shared_files) == []
    assert runner_jobs(repo, tmp_path / "none", files=shared_files) == []


def test_truncated_runner_plist_is_skipped_beside_good_job(tmp_path, shared_files):
    repo, agents = tmp_path / "repo", tmp_path / "LaunchAgents"
    job(shared_files, agents, "com.bob.codeteam-land.good", repo / "bin/codeteam-land", tmp_path / "a.toml", "queue-run")
    data = shared_files.read_bytes(agents / "com.bob.codeteam-land.good.plist")
    shared_files.write(agents / "com.bob.codeteam-land.a-truncated.plist", data[:len(data) // 2])
    assert runner_jobs(repo, agents, files=shared_files) == [(tmp_path / "a.toml", "queue-run")]


@pytest.mark.parametrize("jobs, expected", [
    pytest.param([("com.bob.codeteam-land.zulu", "repo", "old.toml"),
                  ("com.codeteam.codeteam-land.alpha", "repo", "new.toml")],
                 ["old.toml", "new.toml"], id="both-prefixes-in-file-order"),
    pytest.param([("com.bob.codeteam-land.mortar", "repo", "old.toml"),
                  ("com.codeteam.codeteam-land.mortar", "repo", "new.toml")], ["new.toml"], id="new-wins"),
    pytest.param([("com.bob.codeteam-land.mortar", "repo", "old.toml"),
                  ("com.codeteam.codeteam-land.mortar", "other", "new.toml")], ["old.toml"], id="other-checkout"),
    pytest.param([("com.bob.codeteam-land.mortar", "repo", "old.toml"),
                  ("com.codeteam.codeteam-land.mortar", "broken", "new.toml")], ["old.toml"], id="broken-plist"),
])
def test_runner_jobs_prefix_selection(tmp_path, jobs, expected, shared_files):
    repo, agents = tmp_path / "repo", tmp_path / "LaunchAgents"
    for label, owner, manifest in jobs:
        if owner == "broken":
            shared_files.write(agents / f"{label}.plist", "not a plist")
        else:
            job(shared_files, agents, label, tmp_path / owner / "bin/codeteam-land", tmp_path / manifest, "queue-run")
    assert runner_jobs(repo, agents, files=shared_files) == [(tmp_path / name, "queue-run") for name in expected]
