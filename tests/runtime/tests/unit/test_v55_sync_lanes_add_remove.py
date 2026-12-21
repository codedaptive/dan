# codechi:test zut
from copy import deepcopy
from types import SimpleNamespace

import pytest

from dan.model.process import Result


NEW = {"path": "pkg/new", "role": "owner", "job": "", "guide": "pkg/new/AGENTS.md",
       "repo": "", "ref": "", "workdir": "", "owns": ["pkg/new"], "test": ""}
APP = {"path": "pkg/app", "role": "owner", "job": "", "guide": "pkg/app/AGENTS.md",
       "repo": "", "ref": "", "workdir": "", "owns": ["pkg/app"], "test": ""}


@pytest.mark.parametrize("specs,initial,expected,failed_git,unchanged", [
    pytest.param([{"name": "new", "path": "pkg/new", "owns": ["pkg/new"]}],
                 {"lanes": {}}, {"lanes": {"new": NEW}}, "", False, id="added"),
    pytest.param([], {"lanes": {"old": {"path": "pkg/old"}}},
                 {"lanes": {}}, "", False, id="removed"),
    pytest.param([{"name": "app", "path": "pkg/app"}],
                 {"lanes": {"app": {"path": "pkg/app", "job": "keep"}}},
                 {"lanes": {"app": {"path": "pkg/app", "job": "keep"}}},
                 "cat-file", False, id="skipped-path"),
    pytest.param([{"glob": "pkg/*"}],
                 {"lanes": {"app": {"path": "pkg/app", "job": "keep"}}},
                 {"lanes": {"app": {"path": "pkg/app", "job": "keep"}}},
                 "ls-tree", False, id="skipped-glob"),
    pytest.param([{"glob": "pkg/*"}],
                 {"lanes": {"app": {"path": "./pkg/app/", "job": "keep"}}},
                 {"lanes": {"app": {"path": "pkg/app", "job": "", "owns": [], "test": "",
                                    "role": "owner", "guide": "pkg/app/AGENTS.md"}}},
                 "", False, id="glob-path-differs"),
    pytest.param([{"glob": "pkg/*"}],
                 {"lanes": {"app": {"path": "pkg/app/", "job": "keep"}}},
                 {"lanes": {"app": {"path": "pkg/app/", "job": "keep"}}},
                 "ls-tree", True, id="skipped-glob-path-differs"),
    pytest.param([{"name": "app", "path": "pkg/app", "owns": ["pkg/app"]},
                  {"name": "new", "path": "pkg/new", "owns": ["pkg/new"]}],
                 {"lanes": {"app": APP}, "lane_subset": ["app"]},
                 {"lanes": {"app": APP}, "lane_subset": ["app"]},
                 "", False, id="subset-not-widened"),
    pytest.param([{"repo": "/x", "ref": "r"}],
                 {"lanes": {"old": {"path": "pkg/old"}}},
                 {"lanes": {"old": {"path": "pkg/old"}}},
                 "", True, id="failed-discovery"),
    pytest.param([{"name": "app", "path": "pkg/app", "owns": ["pkg/app"]}],
                 {"lanes": {"app": {"path": "old", "role": "owner", "job": "",
                                    "guide": "pkg/app/AGENTS.md", "repo": "", "ref": "",
                                    "workdir": "", "owns": ["src/old"], "test": "",
                                    "jin_checks": {"unit": ["old"]}}}},
                 {"lanes": {"app": APP}}, "", False, id="updated"),
])
def test_sync_lanes(runtime_session, shared_files, tmp_path, specs, initial, expected, failed_git, unchanged):
    def git(request):
        args = request.argv[3:]
        assert args[0] in ("cat-file", "ls-tree", "rev-parse")
        return 0, Result(int(args[0] == failed_git), b"app\n" if args[0] == "ls-tree" else b"")

    runtime_session.ports.proc.programs["git"] = git
    t = SimpleNamespace(team_file=tmp_path / "team.json", base="main", repo=tmp_path, lane_specs=specs, m={})
    team = deepcopy(initial)
    runtime_session.save_json(t.team_file, team)
    before = shared_files.read_bytes(t.team_file)
    sessions = tmp_path / "sessions.json"
    shared_files.write(sessions, b'{ "sessions": ["old"] }\n')
    runtime_session.sync_lanes(t, team)
    assert runtime_session.load_json(t.team_file, {}) == expected
    assert team == expected
    assert shared_files.read_bytes(sessions) == b'{ "sessions": ["old"] }\n'
    if unchanged:
        assert shared_files.read_bytes(t.team_file) == before


@pytest.mark.parametrize("team,chosen,all_lanes,expected", [
    pytest.param({"lanes": {}}, {"app": {"path": "pkg/app"}}, False,
                 {"lanes": {"app": {"path": "pkg/app"}}, "lane_subset": ["app"]}, id="subset"),
    pytest.param({"lanes": {}}, {"app": {"path": "pkg/app"}}, True,
                 {"lanes": {"app": {"path": "pkg/app"}}}, id="all"),
    pytest.param({"lanes": {}, "lane_subset": ["old"]}, {"app": {"path": "pkg/app"}}, True,
                 {"lanes": {"app": {"path": "pkg/app"}}}, id="all-clears-subset"),
    pytest.param({"lanes": {}, "lane_subset": ["old"]}, {}, False,
                 {"lanes": {}}, id="empty-clears-subset"),
])
def test_record_lanes(team, chosen, all_lanes, expected):
    from dan.runtime.init.record_lanes import record_lanes

    team = deepcopy(team)
    record_lanes(team, chosen, all_lanes)
    assert team == expected
