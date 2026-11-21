from zone_tool.job_line import job_line


def test_team_guarantee_is_appended_to_job_line():
    job = {"ticket": "T1", "class": "dev", "state": "done", "team": "team-moot", "session": "s1",
           "worktree": "/x", "cost": 1, "exit": 0, "guarantee": "team"}
    assert job_line(job) == "T1 dev done team-moot s1 /x cost=1 done exit 0 guarantee=team"


def test_job_without_truthy_guarantee_keeps_original_line():
    job = {"ticket": "T1", "class": "dev", "state": "done", "team": "team-moot", "session": "s1",
           "worktree": "/x", "cost": 1, "exit": 0}
    assert job_line(job) == "T1 dev done team-moot s1 /x cost=1 done exit 0"
    job["guarantee"] = ""
    assert job_line(job) == "T1 dev done team-moot s1 /x cost=1 done exit 0"
