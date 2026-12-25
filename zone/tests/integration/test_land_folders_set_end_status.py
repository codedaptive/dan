# codechi:test zit
import json
import subprocess
from types import SimpleNamespace

import pytest

from dan.landing.folders.set_command import cmd_set
from dan.landing.land_files import SETS_FILE
from dan.landing.publication.end_published_set import end_published_set
from dan.model.errors import WujiRefused
from dan.model.release_result import ReleaseResult
from dan.paths.landing import PUBLISHED_FILE
from test_landing_sets import named_set_case


@pytest.mark.parametrize("end_path,outcome,release_base,expected_base,status_count", [
    pytest.param("set-end", "released", "release-base", "release-base", 1, id="set-end-released"),
    pytest.param("publish-end", "released", "release-base", "release-base", 1, id="publish-end-released"),
    pytest.param("publish-member", "released", "release-base", "release-base", 1, id="publish-member-released"),
    pytest.param("set-end", "not-on-partners", None, None, 1, id="set-end-not-on-partners"),
    pytest.param("set-end", "released", None, "status-base", 2, id="set-end-base-fallback"),
    pytest.param("set-end", "refused", None, None, 1, id="set-end-refusal"),
])
def test_end_set_reads_status_once_per_member(
    named_set_case, capsys, end_path, outcome, release_base, expected_base, status_count
):
    ports, team, _ = named_set_case
    members = [("app", "APP", "web"), ("web", "WEB", "app")]
    trees = {wo: team.root / f"{zone}-request" for zone, wo, _ in members}
    for zone, wo, partner in members:
        subprocess.run(["git", "init", "-q", str(trees[wo])], check=True, capture_output=True)
        team.save_wo({"zone": zone, "wo": wo, "workspace": wo, "tree": str(trees[wo]),
                      "partners": [partner], "v55_set": "pair", "merge_parents": ["base", partner]})
    outside_tree = team.root / "app-other-request"
    subprocess.run(["git", "init", "-q", str(outside_tree)], check=True, capture_output=True)
    outside = {"zone": "app", "wo": "OTHER", "workspace": "OTHER", "tree": str(outside_tree),
               "partners": ["web"], "v55_set": "pair", "merge_parents": ["base", "web"], "held": True}
    team.save_wo(outside)
    if end_path == "publish-member":
        other_web_tree = team.root / "web-other-request"
        subprocess.run(["git", "init", "-q", str(other_web_tree)], check=True, capture_output=True)
        other_web = {"zone": "web", "wo": "OTHER-WEB", "workspace": "OTHER-WEB", "tree": str(other_web_tree),
                     "partners": ["app"], "v55_set": "pair", "merge_parents": ["base", "app"], "held": True}
        team.save_wo(other_web)

    status_calls = []
    release_calls = []

    def status(*args, **kwargs):
        status_calls.append(args[1])
        ports.clock.sleep(2.0)
        return {"base": "status-base", "partners": []}

    def release(tree):
        release_calls.append(tree)
        if outcome == "refused":
            raise WujiRefused({"exit": 5, "outcome": "failed", "lines": []})
        if outcome == "not-on-partners":
            return ReleaseResult("not-on-partners", None, None, None)
        return ReleaseResult("released", release_base, "f", "t")

    ports.history.codeteam_ccwuji = status
    ports.history.release_folder = release
    if end_path in ("publish-end", "publish-member"):
        team.save_record(team.dir / SETS_FILE, {"pair": {
            "named": "2026-12-15", "members": [
                {"zone": "app", "wo": "APP"}, {"zone": "web", "wo": "WEB"},
            ], "squashed": {"app": "C1", "web": "W1"},
        }})
        published = [("app", "APP", "C1")]
        if end_path == "publish-end":
            published.append(("web", "WEB", "W1"))
        for zone, wo, change_id in published:
            ports.files.append(team.dir / PUBLISHED_FILE, json.dumps({
                "time": "2026-12-15", "zone": zone, "change_id": change_id, "wos": [wo],
            }) + "\n")
        end_published_set(ports, team, "app")
    elif outcome == "refused":
        with pytest.raises(SystemExit):
            cmd_set(ports, team, SimpleNamespace(end=True, name="pair", members=[]))
    else:
        cmd_set(ports, team, SimpleNamespace(end=True, name="pair", members=[]))

    output = capsys.readouterr()
    for _, wo, _ in members:
        expected_count = 0 if end_path == "publish-member" and wo == "APP" else status_count
        assert status_calls.count(str(trees[wo])) == expected_count
    assert str(outside_tree) not in status_calls
    assert str(outside_tree) not in release_calls
    assert team.wo("OTHER") == outside
    if end_path == "publish-member":
        assert str(other_web_tree) not in status_calls
        assert str(other_web_tree) not in release_calls
        assert team.wo("OTHER-WEB") == other_web
        assert release_calls == [str(trees["WEB"])]
        assert team.wo("APP") == {"zone": "app", "wo": "APP", "workspace": "APP", "tree": str(trees["APP"]),
                                  "partners": ["web"], "v55_set": "pair", "merge_parents": ["base", "web"]}
        assert team.wo("WEB") == {"zone": "web", "wo": "WEB", "workspace": "WEB", "tree": str(trees["WEB"]),
                                  "base": "release-base", "zone_boundary": "release-base"}
        assert "pair" in json.loads(ports.files.read_text(team.dir / SETS_FILE))
        return
    if end_path == "set-end":
        progress = [line.split() for line in output.out.splitlines() if "queried" in line.split()]
        assert sorted(progress) == [
            ["set", "pair:", "APP", "queried", "in", "2.0s"],
            ["set", "pair:", "WEB", "queried", "in", "2.0s"],
        ]
    if outcome == "refused":
        assert len(release_calls) == 1
        for _, wo, _ in members:
            assert f"{wo} {trees[wo]}" in output.err
        assert "pair" in json.loads(ports.files.read_text(team.dir / SETS_FILE))
        return

    assert sorted(release_calls) == sorted(str(tree) for tree in trees.values())
    for zone, wo, partner in members:
        expected = {"zone": zone, "wo": wo, "workspace": wo, "tree": str(trees[wo])}
        if expected_base is not None:
            expected.update(base=expected_base, zone_boundary=expected_base)
        assert team.wo(wo) == expected
        drop = f"set pair: {wo} drops its partner merge {partner} in {trees[wo]}"
        assert (drop in output.out.splitlines()) is (outcome == "released")
        assert f"set pair: {wo} taken out of the set" in output.out.splitlines()
    assert "pair" not in json.loads(ports.files.read_text(team.dir / SETS_FILE))
    if end_path == "set-end":
        assert ports.files.exists(team.dir / "sets/pair.retired.json")
        retired = json.loads(ports.files.read_text(team.dir / "sets/pair.retired.json"))
        if outcome == "released":
            assert {m["wo"]: m["outcome"] for m in retired["members"]} == {"APP": "released", "WEB": "released"}
