import json
import os
from unittest.mock import patch

import pytest

from conftest import integration_only
from deck_support import ReadOnlyHerdr, orc_team, put_file, write_jsonl
from codeteam2.deck import collect


@integration_only
@pytest.mark.parametrize(("case", "want"), [
    pytest.param("records", {"review_waiting": 1, "review_oldest_s": 3600.0, "held": 2,
                             "promoted_age_s": 300.0}, id="review-holds-promote-publish"),
    pytest.param("absent", None, id="no-land-folder"),
    pytest.param("invalid", {"review_waiting": 1, "review_oldest_s": 3600.0, "held": 0,
                             "promoted_age_s": None}, id="invalid-queue-entry"),
    pytest.param("running", {"review_waiting": 0, "review_oldest_s": None, "held": 0,
                             "promoted_age_s": None}, id="live-integration-stage"),
    pytest.param("home", {"review_waiting": 1, "review_oldest_s": 3600.0, "held": 0,
                          "promoted_age_s": None}, id="no-worktree-root-lands-under-home"),
])
def test_collect_landing(tmp_path, case, want):
    dirs, _, _ = orc_team(tmp_path)
    land = tmp_path / "team-tessa" / "land"
    if case == "home":
        # land's folder for a manifest without worktree_root: ~/devlop/team-<stem>/land.
        (dirs["teams_dir"] / "tessa.toml").write_text(
            f'product = "tessa"\nrepo = {json.dumps(str(tmp_path / "repo-tessa"))}\nbase = "main"\n')
        land = tmp_path / "devlop" / "team-tessa" / "land"
    if case != "absent":
        put_file(land / "queue" / "a.json", json.dumps({"wos": ["a"], "review": "pending",
                                                         "queued": "2023-11-14T14:13:20-06:00"}))
        put_file(land / "reviews" / "a.json", json.dumps({"reviewers": {"Kong": "pending"},
                                                            "requested": "2023-11-14T15:13:20-06:00"}))
    if case == "records":
        put_file(land / "queue" / "b.json", json.dumps({"wos": ["b"], "review": "pending", "hold": True}))
        put_file(land / "queue" / "c.json", json.dumps({"wos": ["c"], "review": "pending",
                                                        "hold": {"by": "Kong", "at": "2023-11-14T15:13:20-06:00",
                                                                 "because": "review"}}))
        write_jsonl(land / "landed.log", [{"time": "2023-11-14T16:03:20-06:00", "promote": "abc", "to": "main"}])
        write_jsonl(land / "v55-published.jsonl", [{"time": "2023-11-14T16:08:20-06:00", "commit": "def"}])
    elif case == "invalid":
        put_file(land / "queue" / "broken.json", '{"wos":')
    elif case == "running":
        put_file(tmp_path / "run" / "restart" / "stages" / "integration.json",
                 json.dumps({"name": "integration step of a", "pid": 4242}))
    # The team row's free space would run osascript; this test is about the land records.
    with patch.dict(os.environ, {"HOME": str(tmp_path)}), \
            patch("codeteam2.deck.collect._team_row.disk_free_gib", return_value=100.0):
        snapshot = collect.collect(now=1_700_000_000, herdr=ReadOnlyHerdr([], []),
                                   ps_text=" 4242 00:10 integration\n", tasks_dir=tmp_path / "tasks", **dirs)
    assert len(snapshot["teams"]) == 1
    team = snapshot["teams"][0]
    if case != "home":
        assert team["root"] == str(tmp_path / "team-tessa")
    if want is None:
        assert "landing" not in team
    else:
        assert team["landing"] == want
