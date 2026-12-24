# codechi:test zit
from copy import deepcopy
from types import SimpleNamespace

import pytest

from dan.model.process import Result


NEW = {"path": "pkg/new", "role": "owner", "job": "", "guide": "pkg/new/AGENTS.md",
       "repo": "", "ref": "", "workdir": "", "owns": ["pkg/new"], "test": ""}
APP = {"path": "pkg/app", "role": "owner", "job": "", "guide": "pkg/app/AGENTS.md",
       "repo": "", "ref": "", "workdir": "", "owns": ["pkg/app"], "test": ""}
OWNER = {"path": "packages/kits/PersistenceKit", "role": "owner", "job": "",
         "guide": "packages/kits/PersistenceKit/AGENTS.md", "repo": "", "ref": "", "workdir": "",
         "owns": ["packages/libs/SQLCipher"], "test": ""}
LIBRARIES = {"path": "packages/libs", "role": "owner", "job": "", "guide": "packages/libs/AGENTS.md",
             "repo": "", "ref": "", "workdir": "", "owns": [], "test": ""}


@pytest.mark.parametrize("specs,initial,expected,failed_git,unchanged,output", [
    pytest.param([{"name": "new", "path": "pkg/new", "owns": ["pkg/new"]}],
                 {"lanes": {}}, {"lanes": {"new": NEW}}, "", False, None, id="added"),
    pytest.param([], {"lanes": {"old": {"path": "pkg/old"}}},
                 {"lanes": {}}, "", False, None, id="removed"),
    pytest.param([{"name": "app", "path": "pkg/app"}],
                 {"lanes": {"app": {"path": "pkg/app", "job": "keep"}}},
                 {"lanes": {"app": {"path": "pkg/app", "job": "keep"}}},
                 "cat-file", False, None, id="skipped-path"),
    pytest.param([{"glob": "pkg/*"}],
                 {"lanes": {"app": {"path": "pkg/app", "job": "keep"}}},
                 {"lanes": {"app": {"path": "pkg/app", "job": "keep"}}},
                 "ls-tree", False, None, id="skipped-glob"),
    pytest.param([{"glob": "pkg/*"}],
                 {"lanes": {"app": {"path": "./pkg/app/", "job": "keep"}}},
                 {"lanes": {"app": {"path": "pkg/app", "job": "", "owns": [], "test": "",
                                    "role": "owner", "guide": "pkg/app/AGENTS.md"}}},
                 "", False, None, id="glob-path-differs"),
    pytest.param([{"glob": "pkg/*"}],
                 {"lanes": {"app": {"path": "pkg/app/", "job": "keep"}}},
                 {"lanes": {"app": {"path": "pkg/app/", "job": "keep"}}},
                 "ls-tree", True, None, id="skipped-glob-path-differs"),
    pytest.param([{"name": "app", "path": "pkg/app", "owns": ["pkg/app"]},
                  {"name": "new", "path": "pkg/new", "owns": ["pkg/new"]}],
                 {"lanes": {"app": APP}, "lane_subset": ["app"]},
                 {"lanes": {"app": APP}, "lane_subset": ["app"]},
                 "", False, ("new", "app"), id="subset-not-widened"),
    pytest.param([{"repo": "/x", "ref": "r"}],
                 {"lanes": {"old": {"path": "pkg/old"}}},
                 {"lanes": {"old": {"path": "pkg/old"}}},
                 "", True, None, id="failed-discovery"),
    pytest.param([{"name": "app", "path": "pkg/app", "owns": ["pkg/app"]}],
                 {"lanes": {"app": {"path": "old", "role": "owner", "job": "",
                                    "guide": "pkg/app/AGENTS.md", "repo": "", "ref": "",
                                    "workdir": "", "owns": ["src/old"], "test": "",
                                    "jin_checks": {"unit": ["old"]}}}},
                 {"lanes": {"app": APP}}, "", False, None, id="updated"),
    pytest.param([{"name": "PersistenceKit", "path": "packages/kits/PersistenceKit",
                   "owns": ["packages/libs/SQLCipher"]}, {"glob": "packages/libs/*"}],
                 {"lanes": {"PersistenceKit": OWNER}, "lane_subset": ["PersistenceKit"]},
                 {"lanes": {"PersistenceKit": OWNER}, "lane_subset": ["PersistenceKit"]},
                 "", False, ("line", "SQLCipher", "PersistenceKit"), id="covered-glob-before-subset"),
    pytest.param([{"name": "PersistenceKit", "path": "packages/kits/PersistenceKit",
                   "owns": ["packages/libs/SQLCipher"]}, {"glob": "packages/libs/*"}],
                 {"lanes": {"PersistenceKit": OWNER}}, {"lanes": {"PersistenceKit": OWNER}},
                 "", False, ("line", "SQLCipher", "PersistenceKit"), id="covered-glob-not-added"),
    pytest.param([{"name": "libraries", "path": "packages/libs"},
                  {"glob": "packages/libs/*", "owns": ["packages/libs"]}],
                 {"lanes": {"libraries": LIBRARIES}}, {"lanes": {"libraries": LIBRARIES}},
                 "", True, ("line", "SQLCipher", "libraries"), id="inherited-glob-not-added"),
    pytest.param([{"name": "new", "path": "pkg/new", "owns": ["pkg/new"]}],
                 {"lanes": {}}, {"lanes": {}}, "", False,
                 ("line", "new", "{lane_dir}"), id="folder-missing-not-added"),
])
def test_sync_lanes(runtime_session, shared_files, tmp_path, capsys, specs, initial, expected, failed_git, unchanged, output):
    def git(request):
        args = request.argv[3:]
        assert args[0] in ("cat-file", "ls-tree", "rev-parse")
        names = b"SQLCipher\n" if output and output[0] == "line" and output[1] == "SQLCipher" else b"app\n"
        return 0, Result(int(args[0] == failed_git), names if args[0] == "ls-tree" else b"")

    runtime_session.ports.proc.programs["git"] = git
    t = SimpleNamespace(team_file=tmp_path / "team.json", base="main", repo=tmp_path, lane_specs=specs, m={},
                        lane_dir=lambda name: tmp_path / "workcrews" / name)
    if not output or output[-1] != "{lane_dir}":
        for name in ("new", "app", "SQLCipher"):
            shared_files.ensure_folder(t.lane_dir(name))
    team = deepcopy(initial)
    runtime_session.save_json(t.team_file, team)
    before = shared_files.read_bytes(t.team_file)
    sessions = tmp_path / "sessions.json"
    shared_files.write(sessions, b'{ "sessions": ["old"] }\n')
    runtime_session.sync_lanes(t, team)
    assert runtime_session.load_json(t.team_file, {}) == expected
    assert team == expected
    assert shared_files.read_bytes(sessions) == b'{ "sessions": ["old"] }\n'
    if output is not None:
        stdout = capsys.readouterr().out
        if output[0] == "line":
            expected_detail = output[2].replace("{lane_dir}", str(t.lane_dir(output[1])))
            assert any(output[1] in line and expected_detail in line for line in stdout.splitlines())
        else:
            assert output[1] not in stdout
            assert output[0] in stdout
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
