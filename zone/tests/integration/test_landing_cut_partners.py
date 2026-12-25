# codechi:test zit
"""Partner advice follows the zone's unpublished work, even after Wuji retires a request."""
from types import SimpleNamespace

import pytest

from dan.fakes.team import RequestTeam
from dan.landing.folders.membership import request_partners, warn_missing_partners
from dan.landing.folders.missing_partner_sides import missing_partner_sides
from dan.landing.folders import join as joining, sets
from dan.landing.wo_trees import cut
from dan.testing.landing_folders import folder_case
from real_requests import real_join_case
from test_landing_sets import named_set_case


def test_partner_side_uses_kept_joined_request(tmp_path, monkeypatch):
    repo, ports, team, _, request, git = real_join_case(tmp_path, monkeypatch)
    tip = git(request, "rev-parse", "HEAD")
    monkeypatch.setattr(ports, "find_tool", lambda name: (None, []))
    joining.cmd_join(ports, team, SimpleNamespace(wo="R"))
    assert request.exists()
    ref = sets.partner_side(ports, team, "app/R")
    assert ref == "refs/heads/req/app/rwt-R"
    assert git(repo, "rev-parse", ref) == tip


def test_partner_side_ignores_unjoined_stale_kept_tip(named_set_case):
    ports, team, git = named_set_case
    git("commit", "--allow-empty", "-m", "uncontained request")
    git("update-ref", "refs/wuji/dropped/web/rwt-WEB/1/branch", "HEAD")
    assert sets.partner_side(ports, team, "web/WEB") == "refs/heads/zone/web"


@pytest.mark.parametrize("word,expected", [
    pytest.param("core@05357c1c570263883043d3835f11203238f3fac1", "refs/heads/zone/core", id="pinned-zone"),
])
def test_partner_side_pinned_zone(word, expected):
    ports = folder_case()
    assert sets.partner_side(ports, RequestTeam(ports), word) == expected


@pytest.mark.parametrize("case,word,expected", [
    pytest.param("joined-zone-moved", "web", [], id="joined-zone-moved"),
    pytest.param("joined-retired-stale-request", "web", [], id="joined-retired-stale-request"),
    pytest.param("joined-landed-zone-moved", "web", [], id="joined-landed-zone-moved"),
    pytest.param("joined-stale-kept", "web", [], id="joined-stale-kept"),
    pytest.param("recut-open", "web/WEB", ["web/WEB"], id="recut-open"),
    pytest.param("not-joined", "web/WEB", ["web/WEB"], id="not-joined"),
    pytest.param("unjoined-zone-moved", "web", ["web"], id="unjoined-zone-moved"),
])
def test_missing_partner_sides_of_joined_member(named_set_case, case, word, expected):
    ports, team, git = named_set_case
    git("checkout", "-b", "stale", "main")
    git("commit", "--allow-empty", "-m", "separate request")
    stale = git("rev-parse", "HEAD")
    if case in ("joined-retired-stale-request", "recut-open", "not-joined"):
        git("branch", "req/web/rwt-WEB", stale)
    git("checkout", "zone/web")
    git("commit", "--allow-empty", "-m", "joined side")
    joined = git("rev-parse", "HEAD")
    if case == "joined-landed-zone-moved":
        git("branch", "req/web/rwt-WEB", joined)
    if case in ("joined-zone-moved", "joined-stale-kept"):
        git("update-ref", "refs/wuji/dropped/web/rwt-WEB/1/branch",
            joined if case == "joined-zone-moved" else stale)

    app = team.root / "app-request"
    git("worktree", "add", "-b", "req/app/rwt-APP", str(app), joined)
    if case in ("joined-zone-moved", "unjoined-zone-moved", "joined-landed-zone-moved"):
        git("commit", "--allow-empty", "-m", "later web work")

    joined_record = {"wo": "WEB", "zone": "web", "joined": "now"}
    if case in ("joined-retired-stale-request", "recut-open"):
        team.save_record(team.wo_file("WEB").with_suffix(".retired.json"), joined_record)
    if case == "joined-landed-zone-moved":
        team.save_record(team.wo_file("WEB").with_suffix(".landed.json"), joined_record)
    if case in ("joined-zone-moved", "joined-stale-kept"):
        team.save_wo(joined_record)
    if case in ("recut-open", "not-joined"):
        web = team.root / "web-request"
        git("worktree", "add", str(web), "req/web/rwt-WEB")
        team.save_wo({"wo": "WEB", "zone": "web", "tree": str(web)})
    rec = {"wo": "APP", "zone": "app", "tree": str(app), "partners": [word]}
    team.save_wo(rec)

    assert missing_partner_sides(ports, team, rec) == expected


@pytest.fixture
def zone():
    ports = folder_case(cut_partners=lambda team, zone, wo, partners: partners)
    team = RequestTeam(ports)
    team.zones = {"CorpusKit": [], "ModelRuntimeKit": [], "Storage": []}
    history = ports.git_history
    history.init(str(team.repo))
    history.commit(team.repo, "published\n\nWuji-Request: rwt-old", allow_empty=True)
    history.create_branch(team.repo, "zone/CorpusKit", "main")
    history.checkout(team.repo, "zone/CorpusKit")
    team.save_wo(dict(wo="old", zone="CorpusKit", joined="then", partners=["Storage"]))
    return team, ports


@pytest.mark.parametrize("partners, expected", [
    pytest.param(["runners/gone"], ["runners"], id="gone"),
    pytest.param(["store/live"], ["store/live"], id="open"),
    pytest.param(["edges"], ["edges"], id="zone"),
])
def test_request_partners_gone_request_is_its_zone(partners, expected):
    ports = folder_case()
    team = RequestTeam(ports)
    team.save_wo(dict(wo="cli-req", zone="cli", partners=partners))
    if partners == ["store/live"]:
        tree = team.root / "wo/store/live"
        team.save_wo(dict(wo="live", zone="store", tree=str(tree)))
        ports.files.ensure_folder(tree)
    assert request_partners(ports, team, "cli", "cli-req") == expected


@pytest.mark.parametrize("state", ["live", "retired", "recut"])
def test_missing_partner_warns_once_via_newest_reachable_request(zone, state, capsys):
    team, ports = zone
    history = ports.git_history
    record = dict(wo="pair", zone="CorpusKit", joined="now", partners=["ModelRuntimeKit/first", "Storage"])
    if state == "live":
        team.save_wo(record)
    else:
        team.save_record(team.wo_file("pair").with_suffix(".retired.json"), record)
        if state == "recut":
            team.save_wo(dict(wo="pair", zone="CorpusKit", partners=["Other"]))
    history.commit(team.repo, "first\n\nWuji-Request: rwt-pair", allow_empty=True)
    commit = history.commit(team.repo, "second\n\nWuji-Request: rwt-pair\nWuji-Zone: CorpusKit", allow_empty=True)
    history.commit(team.repo, "unrelated", allow_empty=True)
    warn_missing_partners(ports, team, "CorpusKit", ["Storage/now"])
    assert capsys.readouterr() == ("", f"zone/CorpusKit's head needs ModelRuntimeKit's commits "
                                      f"(via {commit[:12]}); name a set: codeteam-land {team.manifest} set "
                                      "NAME CorpusKit:WO ModelRuntimeKit:WO\n")


@pytest.mark.parametrize("named", ["ModelRuntimeKit", "ModelRuntimeKit/request"])
def test_named_unjoined_foreign_or_published_partners_are_silent(zone, named, capsys):
    team, ports = zone
    team.save_wo(dict(wo="pair", zone="CorpusKit", joined="now", partners=["ModelRuntimeKit/work"]))
    team.save_wo(dict(wo="wrong", zone="Other", joined="now", partners=["Storage"]))
    team.save_wo(dict(wo="pending", zone="CorpusKit", partners=["Storage"]))
    ports.git_history.commit(team.repo, "Request: pair, Request: pending. Request: wrong", allow_empty=True)
    warn_missing_partners(ports, team, "CorpusKit", [named])
    assert capsys.readouterr() == ("", "")


def test_warning_precedes_cut_and_preserves_stdout(zone, monkeypatch, capsys):
    team, ports = zone
    team.save_wo(dict(wo="pair", zone="CorpusKit", joined="now", partners=["Storage"]))
    commit = ports.git_history.commit(team.repo, "Request: pair", allow_empty=True)
    target = team.root / "wo/CorpusKit/fresh"

    def create(ports, team, zone, wo, paths, partners, goal, done):
        assert partners is None
        assert capsys.readouterr() == ("", f"zone/CorpusKit's head needs Storage's commits "
                                          f"(via {commit[:12]}); name a set: codeteam-land {team.manifest} set "
                                          "NAME CorpusKit:WO Storage:WO\n")
        return target

    monkeypatch.setattr(cut, "wo_cut_folder", create)
    cut.cmd_wo_cut(ports, team, SimpleNamespace(zone="CorpusKit", wo="fresh", goal="g", done="d"))
    assert capsys.readouterr() == (f"{target}\n", "")


def test_merged_request_warns_but_torn_record_does_not_block_cut(zone, capsys):
    team, ports = zone
    history = ports.git_history
    team.save_wo(dict(wo="pair", zone="CorpusKit", joined="now", partners=["Storage"]))
    ports.files.write_text(team.wo_file("torn"), "{")
    tree = history.write_tree(team.repo)
    side = history.commit_tree(team.repo, tree, ("main",), "save\n\nWuji-Request: rwt-pair")
    head = history.commit(team.repo, "Request: torn", allow_empty=True)
    merge = history.commit_tree(team.repo, tree, (head, side), "joined")
    history.update_ref(team.repo, "refs/heads/zone/CorpusKit", merge)
    warn_missing_partners(ports, team, "CorpusKit", [])
    assert capsys.readouterr().err == (f"zone/CorpusKit's head needs Storage's commits "
                                      f"(via {side[:12]}); name a set: codeteam-land {team.manifest} set "
                                      "NAME CorpusKit:WO Storage:WO\n")
